"""What the database allows, asked as the people themselves: the rules hold without the app."""

from __future__ import annotations

import json
from typing import Any

import pytest

from tests.cloud.platform import SUPABASE, Database, Refused

ITEM = "insert into items (kind, title, license, content) values ('prompt', '{}', 'MIT', 'x')"


def role(db: Database, person: str, name: str) -> str:
    db.sql(f"update standing set role = '{name}' where id = '{person}'")
    return person


def publish(db: Database, id_: str, owner: str, fine: str = "true, ''") -> str:
    """What the Edge Function does around its look at the files."""
    proof = db.sql(f"select begin_publication('{id_}', '{owner}')")
    return db.sql(f"select finish_publication('{id_}', '{proof}', {fine})") if proof else ""


def item(db: Database, owner: str, title: str = "A good prompt", *, public: bool = True) -> str:
    id_ = db.as_person(owner, f"{ITEM.format(title)} returning id")
    if public:
        publish(db, id_, owner)
    return id_


def refused(db: Database, person: str | None, words: str, says: str) -> None:
    with pytest.raises(Refused, match=says):
        db.as_person(person, words)


def test_every_table_has_row_level_security_and_a_policy(db: Database) -> None:
    open_ = db.sql(
        "select string_agg(c.relname, ',') from pg_class c join pg_namespace n on n.oid = "
        "c.relnamespace where n.nspname in ('public', 'private') and c.relkind in ('r', 'p') and "
        "not c.relrowsecurity"
    )
    assert open_ == ""
    without = db.sql(
        "select string_agg(tablename, ',') from pg_tables t where schemaname = 'public' and not "
        "exists (select from pg_policies p where p.tablename = t.tablename)"
    )
    assert without == ""
    # Rights that visitors have: reading what is public, and nothing else.
    rights = db.sql(
        "select string_agg(distinct table_name || ' ' || privilege_type, ',' order by table_name "
        "|| ' ' || privilege_type) from information_schema.role_table_grants where grantee = "
        "'anon' and table_schema = 'public'"
    )
    assert rights == "comments SELECT,item_files SELECT,items SELECT,profiles SELECT"


def test_functions_with_more_rights_are_only_open_to_whom_they_check(db: Database) -> None:
    def may(who: str) -> set[str]:
        found = db.sql(
            "select coalesce(json_agg(p.proname), '[]') from pg_proc p join pg_namespace n on "
            "n.oid = p.pronamespace where n.nspname = 'public' and "
            f"has_function_privilege('{who}', p.oid, 'execute')"
        )
        return set(json.loads(found))

    assert may("anon") == {"oldest_version"}  # an old app asks before anybody signs in
    assert may("authenticated") == {
        "ban", "mute", "set_role", "people", "count_download", "review_item", "review_comment",
        "my_usage", "withdraw_item", "staff_numbers", "oldest_version", "require_version",
        "give_infinity",
    }  # fmt: skip
    loose = db.sql(
        "select string_agg(p.proname, ',') from pg_proc p join pg_namespace n on n.oid = "
        "p.pronamespace where n.nspname in ('public', 'private') and p.prosecdef and (p.proconfig "
        "is null or not 'search_path=\"\"' = any (p.proconfig))"
    )
    assert loose == ""


def test_a_new_person_gets_a_profile_that_can_be_trusted(db: Database) -> None:
    face = "https://cdn.discordapp.com/avatars/1/a.png"
    good = db.person("Mika", avatar_url=face)
    odd = db.person("x" * 90, avatar_url="https://evil.example/track.png")
    nameless = db.person("\n\t")
    show = "select name || '|' || coalesce(avatar_url, '-') from profiles where id = '{}'"
    assert db.as_person(good, show.format(good)) == f"Mika|{face}"
    assert db.as_person(good, show.format(odd)) == "x" * 40 + "|-"
    assert db.as_person(good, show.format(nameless)).startswith("Ember ")


def test_people_only_reach_their_own_things(db: Database) -> None:
    one, two = db.person("One"), db.person("Two")
    assert db.as_person(one, "select count(*) from settings") == "1"
    assert db.as_person(one, "select id from standing") == one
    look = '{"theme": "purple"}'
    db.as_person(one, f"update settings set look = '{look}'")
    assert db.sql(f"select look ->> 'theme' from settings where id = '{one}'") == "purple"
    assert db.sql(f"select look::text from settings where id = '{two}'") == "{}"
    db.as_person(one, f"update profiles set name = 'Changed' where id = '{two}'")
    assert db.sql(f"select name from profiles where id = '{two}'") == "Two"
    refused(db, one, f"update standing set role = 'admin' where id = '{one}'", "permission denied")
    refused(db, one, "update items set likes = 99", "permission denied")
    refused(db, one, "insert into usage (person) values (auth.uid())", "permission denied")
    refused(db, one, "select * from private.reservations", "permission denied")
    refused(db, one, f"select reserve_tokens('{one}', 5)", "permission denied")
    refused(db, None, "select * from settings", "permission denied")
    assert db.as_person(None, "select count(*) from profiles") == "0"


def test_staff_can_ban_and_mute_and_it_works_at_once(db: Database) -> None:
    admin = role(db, db.person("Admin"), "admin")
    mod = role(db, db.person("Mod"), "moderator")
    bad = db.person("Bad")
    good = db.person("Good")
    its = item(db, bad, "From the bad one")
    comment = f"insert into comments (item, body) values ('{its}', 'Hello') returning id"
    db.as_person(bad, comment)

    refused(db, bad, f"select ban('{good}', 'x')", "Only moderators")
    refused(db, bad, "select * from people()", "Only moderators")
    refused(db, mod, f"select ban('{admin}', 'x')", "other staff")
    refused(db, admin, f"select ban('{admin}', 'x')", "yourself")
    refused(db, mod, f"select set_role('{bad}', 'admin')", "Only admins")

    db.as_person(mod, f"select mute('{bad}', 'rude words', now() + interval '1 hour')")
    refused(db, bad, comment, "row-level security")
    refused(db, bad, ITEM.format("Another one"), "row-level security")
    db.as_person(bad, f"insert into likes (item) values ('{its}')")  # muted people still take part
    db.as_person(mod, f"select mute('{bad}', '', now())")
    db.as_person(bad, comment)

    db.as_person(mod, f"select ban('{bad}', 'spam')")
    refused(db, bad, comment, "row-level security")
    assert "spam" in db.as_person(bad, "select ban_reason from standing")
    seen = f"select count(*) from items where id = '{its}'"
    assert db.as_person(good, seen) == "0"
    refused(db, bad, f"select count_download('{its}')", "cannot be downloaded")
    listed = db.as_person(admin, "select name, role, banned_until from people('ba', true)")
    assert listed == "Bad|member|infinity"
    db.as_person(admin, f"select ban('{bad}', 'sorry', now())")
    assert db.as_person(good, seen) == "1"
    log = db.as_person(mod, "select string_agg(action, ',' order by id) from moderation_log")
    assert log == "mute,unmute,ban,unban"
    assert db.as_person(good, "select count(*) from moderation_log") == "0"

    db.as_person(admin, f"select set_role('{good}', 'moderator')")
    db.as_person(good, "select * from people()")
    db.sql(f"update standing set banned_until = 'infinity' where id = '{mod}'")
    refused(db, mod, f"select ban('{bad}', 'x')", "Only moderators")  # banned staff has no power


def test_only_an_admin_lets_somebody_use_forge_infinity(db: Database) -> None:
    admin = role(db, db.person("Admin"), "admin")
    mod = role(db, db.person("Mod"), "moderator")
    one = db.person("One")
    mine = "select infinity from standing where id = auth.uid()"
    assert db.as_person(one, mine) == "f"
    for who in (one, mod):
        refused(db, who, f"select give_infinity('{one}', true)", "Only admins")
    refused(db, one, f"update standing set infinity = true where id = '{one}'", "permission denied")
    refused(db, None, f"select give_infinity('{one}', true)", "permission denied")

    db.as_person(admin, f"select give_infinity('{one}', true)")
    assert db.as_person(one, mine) == "t"
    assert db.as_person(mod, "select infinity from people('One')") == "t"
    assert db.as_person(mod, "select infinity from people('Mod')") == "f"
    assert db.as_person(mod, "select infinity from people('Admin')") == "t"  # they always may
    db.as_person(admin, f"select give_infinity('{one}', false)")
    assert db.as_person(one, mine) == "f"
    log = "select string_agg(action, ',' order by id) from moderation_log"
    assert db.as_person(mod, log) == "give infinity,take infinity"
    nobody = "00000000-0000-0000-0000-000000000000"
    refused(db, admin, f"select give_infinity('{nobody}', true)", "does not exist")
    db.sql(f"update standing set banned_until = 'infinity' where id = '{admin}'")
    refused(db, admin, f"select give_infinity('{one}', true)", "Only admins")


def test_only_a_check_makes_an_item_public(db: Database) -> None:
    one, two = db.person("One"), db.person("Two")
    its = item(db, one, public=False)
    seen = f"select count(*) from items where id = '{its}'"
    assert (db.as_person(one, seen), db.as_person(two, seen)) == ("1", "0")
    refused(db, one, f"update items set status = 'public' where id = '{its}'", "permission denied")
    refused(db, one, f"select finish_publication('{its}', '{one}', true)", "permission denied")
    refused(db, one, f"select begin_publication('{its}', '{one}')", "permission denied")
    refused(db, one, f"select review_item('{its}', 'publish')", "Only moderators")
    publish(db, its, one)
    assert (db.as_person(two, seen), db.as_person(None, seen)) == ("1", "1")
    db.as_person(two, f"update items set title = 'Mine now' where id = '{its}'")
    db.as_person(two, f"delete from items where id = '{its}'")
    assert db.as_person(two, seen) == "1"
    # Counting changes nothing about it, writing does: then it has to be checked again.
    db.as_person(two, f"insert into likes (item) values ('{its}')")
    assert db.sql(f"select status || likes from items where id = '{its}'") == "public1"
    db.as_person(one, f"update items set content = 'new words' where id = '{its}'")
    assert db.sql(f"select status from items where id = '{its}'") == "draft"


def test_nothing_changes_while_an_item_is_checked(db: Database) -> None:
    one, two = db.person("One"), db.person("Two")
    its = item(db, one, public=False)
    file = f"insert into item_files (item, name, size) values ('{its}', 'a.md', 3) returning path"
    path = db.as_person(one, file)
    status = f"select status from items where id = '{its}'"
    begin = f"select begin_publication('{its}', '{one}')"
    assert db.sql(f"select begin_publication('{its}', '{two}')") == ""  # not theirs
    proof = db.sql(begin)
    assert db.sql(status) == "checking" and db.sql(begin) == ""  # one check at a time
    refused(db, one, file, "your own draft")
    upload = f"insert into storage.objects (bucket_id, name) values ('market', '{path}')"
    refused(db, one, upload, "row-level security")
    refused(db, one, f"select withdraw_item('{its}')", "cannot be changed like this")
    # New words make the check void, also when another one has begun since.
    db.as_person(one, f"update items set content = 'other' where id = '{its}'")
    second = db.sql(begin)
    assert db.sql(f"select finish_publication('{its}', '{proof}', true)") == ""
    assert db.sql(status) == "checking"
    # A check that never ends does not hold it for ever.
    db.sql("update private.checks set at = now() - interval '11 minutes'")
    db.as_person(one, f"select withdraw_item('{its}')")
    assert db.sql(status) == "draft"
    assert db.sql(f"select finish_publication('{its}', '{second}', true)") == ""
    assert db.sql(status) == "draft"
    assert publish(db, its, one) == "public"
    refused(db, two, f"select withdraw_item('{its}')", "cannot be changed like this")
    db.as_person(one, f"select withdraw_item('{its}')")
    assert db.as_person(two, f"select count(*) from items where id = '{its}'") == "0"


def test_staff_closes_reports_that_are_not_true(db: Database) -> None:
    one, two = db.person("One"), db.person("Two")
    mod = role(db, db.person("Mod"), "moderator")
    its = item(db, one)
    db.as_person(two, f"insert into reports (item, reason) values ('{its}', 'spam')")
    numbers = "select staff_numbers()"
    refused(db, two, numbers, "Only moderators")
    assert json.loads(db.as_person(mod, numbers)) == {
        "reports": 1, "waiting": 0, "people": 3, "items": 1,
    }  # fmt: skip
    refused(db, two, f"select review_item('{its}', 'keep')", "Only moderators")
    db.as_person(mod, f"select review_item('{its}', 'keep', 'It is fine')")
    assert db.sql(f"select status || note from items where id = '{its}'") == "public"
    assert json.loads(db.as_person(mod, numbers))["reports"] == 0
    assert db.sql("select action from moderation_log order by id desc limit 1") == "keep"


def test_an_offer_of_an_api_waits_for_staff(db: Database) -> None:
    one, mod = db.person("One"), role(db, db.person("Mod"), "moderator")
    offer = (
        "insert into items (kind, title, license, link) values ('api', 'Free models', 'MIT', {})"
    )
    refused(db, one, offer.format("null"), "violates check constraint")
    refused(db, one, offer.format("'http://plain.example.com'"), "violates check constraint")
    its = db.as_person(one, offer.format("'https://example.com/pricing'") + " returning id")
    status = publish(db, its, one)
    assert status == "waiting"
    db.as_person(mod, f"select review_item('{its}', 'publish')")
    assert db.sql(f"select status from items where id = '{its}'") == "public"


@pytest.mark.parametrize(
    "key",
    [
        "sk-ant-" + "api03-abcdefghijklmnop", "OPENAI=sk-" + "proj-abcdefghijklmnopqrstuv",
        "AIza" + "SyA1234567890abcdefghijklmnopqrstu", "gsk_" + "abcdefghijklmnopqrstuvwx",
        "ghp_" + "abcdefghijklmnopqrstuvwxyz0123456789", "AKIA" + "ABCDEFGHIJKLMNOP",
        "https://discord.com/api/webhooks/1234567890/" + "abcdefghijklmnopqrstuvwxyz",
        "-----BEGIN RSA " + "PRIVATE KEY-----", "sb_secret_" + "abcdefghijklmnopqrst",
    ],
)  # fmt: skip
def test_keys_cannot_be_published(db: Database, key: str) -> None:
    one = db.person("One")
    its = item(db, one)
    refused(db, one, f"insert into comments (item, body) values ('{its}', '{key}')", "like a key")
    words = (
        f"insert into items (kind, title, license, content) values ('code', 'Abc', 'MIT', '{key}')"
    )
    refused(db, one, words, "like a key")


def test_ordinary_words_are_no_keys(db: Database) -> None:
    for words in ("Put your key in OPENAI_API_KEY.", "task-list-with-a-very-long-name-inside-it",
                  "risk-assessment-for-a-large-project-2026", "sk-short"):  # fmt: skip
        assert db.sql(f"select private.has_key('{words}')") == "f", words


def test_files_belong_to_a_draft_and_have_limits(db: Database) -> None:
    one, two = db.person("One"), db.person("Two")
    its = item(db, one, public=False)
    add = "insert into item_files (item, name, size) values ('{}', '{}', {}) returning path"
    path = db.as_person(one, add.format(its, "Read me.MD", 10))
    assert path.startswith(f"{one}/{its}/")
    assert path.endswith(".md")
    refused(db, two, add.format(its, "a.md", 10), "own draft")
    refused(db, one, add.format(its, "a.exe", 10), "does not belong")
    refused(db, one, add.format(its, "../a.md", 10), "violates check constraint")
    refused(db, one, add.format(its, "a.md", 99_000_000), "too large")
    db.sql("update app_limits set person_bytes = 15")
    refused(db, one, add.format(its, "b.md", 10), "space in the marketplace is full")
    db.sql("update app_limits set person_bytes = 1000, item_files = 1")
    refused(db, one, add.format(its, "b.md", 10), "too many files")

    put = "insert into storage.objects (bucket_id, name) values ('market', '{}')"
    refused(db, two, put.format(path), "row-level security")
    refused(db, one, put.format(f"{one}/anything.md"), "row-level security")
    db.as_person(one, put.format(path))
    see = "select count(*) from storage.objects"
    assert (db.as_person(one, see), db.as_person(two, see)) == ("1", "0")
    publish(db, its, one)
    assert (db.as_person(two, see), db.as_person(None, see)) == ("1", "0")
    db.sql("update app_limits set item_files = 9")
    refused(db, one, add.format(its, "c.md", 10), "own draft")  # public now: nothing slips in
    db.as_person(two, "delete from storage.objects")
    assert db.as_person(two, see) == "1"


def test_likes_downloads_and_reports_are_counted_once(db: Database) -> None:
    one, people = db.person("One"), [db.person(f"P{n}") for n in range(3)]
    its = item(db, one)
    like = f"insert into likes (item) values ('{its}')"
    db.as_person(people[0], like)
    refused(db, people[0], like, "duplicate key")
    db.as_person(people[1], like)
    db.as_person(people[1], "delete from likes")
    for _ in range(2):
        db.as_person(people[0], f"select count_download('{its}')")
    assert db.sql(f"select likes || ' ' || downloads from items where id = '{its}'") == "1 1"

    report = f"insert into reports (item, reason) values ('{its}', 'stolen')"
    db.as_person(people[0], report)
    refused(db, people[0], report, "duplicate key")
    db.as_person(people[1], report)
    assert db.sql(f"select status from items where id = '{its}'") == "public"
    db.as_person(people[2], report)
    assert db.sql(f"select status from items where id = '{its}'") == "hidden"
    assert db.as_person(people[0], "select count(*) from reports") == "1"
    db.as_person(one, f"update items set title = 'Again' where id = '{its}'")
    assert db.sql(f"select status from items where id = '{its}'") == "hidden"  # not by the owner
    mod = role(db, db.person("Mod"), "moderator")
    assert db.as_person(mod, "select count(*) from reports where open") == "3"
    db.as_person(mod, f"select review_item('{its}', 'publish', 'It is their own work')")
    assert db.as_person(mod, "select count(*) from reports where open") == "0"


def test_the_log_says_whose_comment_the_reports_hid(db: Database) -> None:
    one, two, *people = [db.person(f"P{n}") for n in range(5)]
    its = item(db, one)
    said = db.as_person(
        two, f"insert into comments (item, body) values ('{its}', 'spam') returning id"
    )
    for person in people:
        db.as_person(
            person,
            f"insert into reports (item, comment, reason) values ('{its}', '{said}', 'spam')",
        )
    assert db.sql(f"select hidden from comments where id = '{said}'") == "t"
    assert db.sql("select status from items") == "public"
    line = db.sql("select subject || ' ' || action || ' ' || reason from moderation_log")
    assert line == f"{two} hide comment reports"


def test_too_much_in_a_short_time_is_refused(db: Database) -> None:
    one = db.person("One")
    its = item(db, one)
    for n in range(10):
        db.as_person(one, f"insert into comments (item, body) values ('{its}', 'Word {n}')")
    refused(db, one, f"insert into comments (item, body) values ('{its}', 'More')", "a lot")


def test_tokens_are_reserved_settled_and_limited(db: Database) -> None:
    one, two = db.person("One"), db.person("Two")
    db.sql("update app_limits set day_tokens = 1000, day_tokens_all = 1500, minute_requests = 3")

    def reserve(person: str, amount: int) -> dict[str, Any]:
        return dict(json.loads(db.sql(f"select reserve_tokens('{person}', {amount})")))

    first = reserve(one, 700)
    assert first["left"] == 300
    assert reserve(one, 400) == {"refused": "day", "left": 300}
    settle = f"select settle_tokens('{first['reservation']}', 100, 50)"
    db.sql(settle)
    db.sql(settle)  # a second time changes nothing
    usage = json.loads(db.as_person(one, "select my_usage()"))
    assert (usage["used"], usage["limit"]) == (150, 1000)
    assert 845 <= usage["left"] <= 850
    assert "reservation" in reserve(two, 900)
    assert reserve(one, 700)["refused"] == "day"  # there is one limit for everybody together
    assert "reservation" in reserve(one, 10)
    assert "reservation" in reserve(one, 10)
    assert reserve(one, 10) == {"refused": "minute"}
    db.sql(f"update standing set banned_until = 'infinity' where id = '{two}'")
    assert reserve(two, 10) == {"refused": "banned"}
    assert db.as_person(two, "select count(*) from usage") == "0"


def test_the_function_knows_the_same_keys_as_the_database() -> None:
    code = (SUPABASE / "functions/forge/index.ts").read_text(encoding="utf-8")
    people = (SUPABASE / "migrations/20261222090000_people.sql").read_text(encoding="utf-8")
    part = people.split("words ~ any (array[")[1].split("\n  ])")[0]
    patterns = [line.strip().rstrip(",").strip("'") for line in part.strip().splitlines()]
    assert len(patterns) >= 14
    for pattern in patterns:
        assert pattern.replace("/", r"\/") in code, pattern
