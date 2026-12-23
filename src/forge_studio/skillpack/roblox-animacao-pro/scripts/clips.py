"""Animation library. Each clip is a handful of designed poses; rig.py turns them into arcs and joints.

Channels: hip (offset), hiprot / spine / look = (lean, yaw, tilt), RH / LH hands, RF / LF feet,
spin (weapon turning inside the hand, degrees), sheath (extra rotation of the stored weapon).
A key only needs the channels that change. `ease` describes how that pose is ARRIVED at.
"""
from rig import Clip, F, G, H, M, S

CLIPS = {}


def clip(*a, **k):
    c = Clip(*a, **k)
    CLIPS[c.name] = c
    return c


# Shared stances, so clips start and end on the same pose and can be chained without popping.
READY = dict(hip=(0, -0.3, 0), hiprot=(4, -18, 0), spine=(6, 4, 0), look=(4, 0, 0),
             LF=F(-0.6, -0.6, 4), RF=F(0.72, 0.62, -38),
             RH=H((0.75, -0.2, -1.05), (-0.16, 0.62, -0.77), (0.0, -0.75, -0.62)),
             LH=H((-1.05, -0.1, -0.85)))
CALM = dict(hip=(0, -0.1, 0), hiprot=(0, -8, 0), spine=(2, 4, 0), look=(0, 0, 0),
            LF=F(-0.5, -0.12, 10), RF=F(0.55, 0.18, -16), RH=H((1.52, -1.0, -0.08)), LH=M(0.0))
CROUCH = dict(hip=(0.05, -0.62, 0.05), hiprot=(14, 28, 0), spine=(20, 36, 0), look=(4, 0, 0),
              LF=F(-0.62, 0.75, 34, 0, 18), RF=F(0.55, -0.8, -4))

# ------------------------------------------------------------------ katana at the hip
c = clip("katana_sacar", 0.95, start="sheath", note="saque limpo, termina em guarda")
c.key(0, **CALM)
c.key(0.24, "out", hip=(0.02, -0.34, -0.02), hiprot=(10, 26, 0), spine=(20, 34, 0), look=(6, 0, 0), RH=S(), LH=M(0),
      LF=F(-0.55, 0.45, 26), RF=F(0.55, -0.4, -6))
c.key(0.36, "io", hip=(0.02, -0.4, 0.0), hiprot=(11, 28, 0), spine=(21, 37, 0), RH=S(0.05), LH=M(0.05))      # thumb pushes the guard
c.key(0.50, "in", hip=(0, -0.36, -0.04), hiprot=(8, 22, 0), spine=(14, 26, 0), RH=S(0.75), LH=M(0.3), sheath=(0, 0, 0))
c.key(0.55, "lin", hiprot=(6, 10, 0), spine=(10, 12, 0), RH=H((0.6, 0.05, -1.75), (-0.95, 0.12, 0.25), (-0.25, 0.1, -0.95)))                 # tip leaves the sheath
c.key(0.60, "lin", hip=(0, -0.3, -0.05), hiprot=(2, -14, 0), spine=(4, -12, 0), look=(2, 0, 0),
      RH=H((1.35, 0.45, -1.5), (0.1, 0.2, -0.97), (0.98, 0.0, 0.1)), LH=M(0.35), sheath=(0, 0, 0))
c.key(0.70, "out", spine=(2, -34, 0), hiprot=(2, -26, 0), RH=H((2.15, 0.75, -0.15), (0.85, 0.42, 0.3), (0.45, -0.6, 0.65)))
c.key(0.95, "io", **READY)
c.mark(0.24, "Hold").mark(0.36, "Grab").mark(0.50, "Whoosh")

c = clip("katana_guardar", 1.55, note="chiburi, encosta o dorso, desliza e clique")
c.key(0, **READY)
c.key(0.16, "out", RH=H((1.0, 0.95, -0.8), (0.25, 0.85, 0.45), (0.1, 0.4, -0.9)), spine=(0, -8, 0))
c.key(0.27, "snap", RH=H((1.75, -0.45, -0.85), (0.62, -0.42, -0.66), (0.4, -0.85, 0.2)), spine=(10, -14, 3), hip=(0, -0.38, 0))
c.key(0.50, "io", RH=H((1.75, -0.45, -0.85), (0.62, -0.42, -0.66), (0.4, -0.85, 0.2)), spine=(8, -12, 2), LH=M(0.1))
c.key(0.66, "io", RH=H((0.75, 0.05, -1.65), (-0.9, -0.1, -0.35), (0.1, 0.75, -0.6)), spine=(10, 0, 0))   # spine of the blade rests on the left hand
c.key(0.82, "io", hip=(0, -0.3, -0.02), hiprot=(8, 22, 0), spine=(14, 26, 0), look=(16, 16, 0), RH=S(0.75), LH=M(0.1),
      LF=F(-0.55, 0.3, 20), RF=F(0.55, -0.35, -8))
c.key(1.16, "io", hiprot=(10, 26, 0), spine=(19, 33, 0), RH=S(0.22), look=(12, 12, 0))
c.key(1.24, "io", RH=S(0.2), look=(4, 0, 0))                                                        # the pause sells the click
c.key(1.29, "snap", RH=S(0.0), hip=(0, -0.36, 0), hiprot=(11, 28, 0), spine=(21, 37, 0))
c.key(1.55, "io", **CALM)
c.mark(0.20, "Whoosh").mark(0.84, "Slide").mark(1.29, "Store").mark(1.29, "Click")

c = clip("iai_corte", 1.35, start="sheath", note="tensao longa, corte em 2 quadros, pose segurada")
c.key(0, **CALM)
c.key(0.28, "out", RH=S(), LH=M(0), **CROUCH)
c.key(0.62, "io", hip=(0.05, -0.76, 0.12), hiprot=(16, 31, 0), spine=(22, 39, 0), RH=S(0.02))       # sinks while holding still
c.key(0.69, "io", RH=S(0.7), spine=(15, 28, 0), hiprot=(12, 22, 0), LH=M(0.4))
c.key(0.71, "lin", hiprot=(8, 4, 0), spine=(9, 6, 0), RH=H((0.6, 0.0, -1.85), (-0.96, 0.05, 0.2), (-0.2, 0.0, -0.97)))
c.key(0.74, "lin", hip=(0, -0.6, -0.35), hiprot=(6, -22, 0), spine=(6, -26, 0), LF=F(-0.7, 1.05, 20, 0, 34), RF=F(0.5, -1.25, -4),
      RH=H((1.35, 0.35, -1.45), (0.25, 0.12, -0.96), (0.95, 0.1, 0.2)))
c.key(0.80, "out", hiprot=(4, -34, 0), spine=(4, -40, -4), RH=H((2.0, 0.7, 0.2), (0.86, 0.3, 0.42), (0.5, -0.1, 0.86)),
      LH=H((-1.35, -0.75, 0.75)))
c.key(1.35, "out", hip=(0, -0.66, -0.4), hiprot=(5, -36, 0), spine=(6, -44, -5), RH=H((1.95, 0.8, 0.4), (0.72, 0.36, 0.6), (0.6, -0.1, 0.78)))
c.mark(0.28, "Hold").mark(0.62, "Grab").mark(0.70, "Whoosh").mark(0.74, "Hit").mark(0.80, "HitEnd")

c = clip("katana_idle", 2.4, loop=True, priority="Idle", note="guarda respirando")
c.key(0, **READY)
c.key(1.2, "io", hip=(0.02, -0.37, 0.01), spine=(8, 3, 0), look=(4, 0, 1), RH=H((0.77, -0.27, -1.03), (-0.14, 0.6, -0.79), (0.0, -0.77, -0.6)),
      LH=H((-1.07, -0.18, -0.82)))

# ------------------------------------------------------------------ combo: right to left, left to right, overhead
c = clip("combo_1", 0.5, note="diagonal descendo da direita")
c.key(0, **READY)
c.key(0.13, "out", hip=(0.05, -0.28, 0.14), hiprot=(0, -30, 0), spine=(-4, -34, 4), RH=H((1.75, 1.55, 0.15), (0.3, 0.65, 0.7), (0.25, 0.7, -0.65)),
      LH=H((-0.95, 0.5, -1.1)))
c.key(0.19, "lin", hip=(0, -0.42, -0.22), hiprot=(8, 6, 0), spine=(12, 8, 0), RH=H((0.75, 0.35, -1.8), (0.1, 0.2, -0.97), (-0.6, -0.75, -0.2)),
      LF=F(-0.55, -0.95, 4))
c.key(0.25, "out", hiprot=(10, 28, 0), spine=(16, 34, -4), RH=H((-0.6, -0.6, -1.25), (-0.8, -0.35, 0.2), (-0.4, -0.7, 0.5)), LH=H((-1.7, -0.1, 0.45)))
c.key(0.5, "out", hip=(0, -0.42, -0.24), spine=(15, 37, -4), RH=H((-0.65, -0.55, -1.2), (-0.72, -0.3, 0.45), (-0.4, -0.75, 0.4)))
c.mark(0.13, "Whoosh").mark(0.18, "Hit").mark(0.25, "HitEnd").mark(0.34, "Cancel")

c = clip("combo_2", 0.48, note="horizontal voltando da esquerda")
c.key(0, hip=(0, -0.42, -0.24), hiprot=(10, 28, 0), spine=(15, 37, -4), look=(4, 0, 0), LF=F(-0.55, -0.95, 4), RF=F(0.72, 0.62, -38),
      RH=H((-0.65, -0.55, -1.2), (-0.72, -0.3, 0.45), (-0.4, -0.75, 0.4)), LH=H((-1.7, -0.1, 0.45)))
c.key(0.12, "out", hiprot=(6, 36, 0), spine=(8, 44, 0), RH=H((-0.75, 0.3, -1.15), (-0.55, 0.2, 0.8), (-0.8, 0.0, -0.55)), LH=H((-1.35, -0.4, 0.3)))
c.key(0.18, "lin", hip=(0.05, -0.5, -0.38), hiprot=(8, 2, 0), spine=(8, 4, 0), RH=H((0.85, 0.3, -1.95), (-0.05, 0.08, -1), (0.97, 0, -0.2)),
      RF=F(0.6, -1.0, -10), LF=F(-0.6, 0.35, 34, 0, 16), LH=H((-1.95, -0.2, -0.45)))
c.key(0.24, "out", hiprot=(6, -28, 0), spine=(8, -36, 4), RH=H((1.95, 0.45, 0.1), (0.84, 0.18, 0.5), (0.5, 0, 0.86)), LH=H((-0.75, 0.3, -2.1)))
c.key(0.48, "out", hiprot=(6, -30, 0), spine=(8, -39, 4), RH=H((1.9, 0.5, 0.35), (0.72, 0.2, 0.66), (0.62, 0, 0.78)))
c.mark(0.12, "Whoosh").mark(0.17, "Hit").mark(0.24, "HitEnd").mark(0.33, "Cancel")

c = clip("combo_3", 0.8, note="finalizador: salta e corta de cima")
c.key(0, hip=(0.05, -0.5, -0.38), hiprot=(6, -30, 0), spine=(8, -39, 4), look=(4, 0, 0), RF=F(0.6, -1.0, -10), LF=F(-0.6, 0.35, 34, 0, 16),
      RH=H((1.9, 0.5, 0.35), (0.72, 0.2, 0.66), (0.62, 0, 0.78)), LH=H((-0.75, 0.3, -2.1)))
c.key(0.14, "out", hip=(0, -0.85, -0.1), hiprot=(16, -10, 0), spine=(18, -14, 0), RH=H((1.9, 0.1, 0.35), (0.35, 0.5, 0.8), (0.3, 0.7, -0.6)), LH=H((-1.6, -0.2, -1.0)))
c.key(0.24, "lin", RH=H((1.75, 1.7, -0.5), (0.2, 0.75, 0.6), (0.1, 0.6, -0.75)), LH=H((-1.6, 1.5, -1.0)))
c.key(0.34, "out", hip=(0, 0.75, -0.2), hiprot=(-12, 0, 0), spine=(-22, 0, 0), look=(20, 0, 0), RH=H((0.45, 2.85, -0.5), (0.0, 0.3, 0.95), (0, 0.95, -0.3)),
      LH=H((-0.33, 2.75, -0.45)), LF=F(-0.55, 0.65, 6, 1.35, 55), RF=F(0.5, -0.45, -4, 1.5, 20))
c.key(0.42, "io", hip=(0, 0.2, -0.3), hiprot=(8, 0, 0), spine=(14, 0, 0), RH=H((0.4, 1.6, -2.1), (0.0, 0.55, -0.83), (0, -0.83, -0.55)),
      LH=H((-0.35, 1.45, -1.95)), LF=F(-0.6, 0.6, 10, 0.5, 40), RF=F(0.5, -0.9, -4, 0.45, 0))
c.key(0.47, "lin", hip=(0, -0.95, -0.35), hiprot=(24, 0, 0), spine=(32, 0, 0), look=(16, 0, 0), RH=H((0.35, -1.5, -2.55), (0.0, -0.18, -0.98), (0, -0.98, 0.18)),
      LH=H((-0.35, -1.5, -2.4)), LF=F(-0.7, 0.9, 16, 0, 38), RF=F(0.55, -1.15, -4))
c.key(0.54, "out", hip=(0, -1.05, -0.35), spine=(36, 0, 0))
c.key(0.8, "out", hip=(0, -0.98, -0.35), RH=H((0.35, -1.5, -2.55), (0.0, -0.18, -0.98), (0, -0.98, 0.18)), LH=H((-0.35, -1.5, -2.4)), spine=(33, 0, 0), look=(8, 0, 0))
c.mark(0.34, "Whoosh").mark(0.43, "Hit").mark(0.47, "Impact").mark(0.50, "HitEnd").mark(0.66, "Cancel")

c = clip("florear", 1.1, note="giro da lamina na mao, bom para inspecionar ou provocar")
c.key(0, spin=0, **READY)
c.key(0.2, "out", hip=(0, -0.2, 0.05), spine=(0, -14, 3), look=(2, 0, 6), RH=H((1.5, 0.35, -1.0), (0.0, 0.95, -0.3), (0, -0.3, -0.95)), spin=20, LH=H((-1.4, -0.65, 0.05)))
c.key(0.75, "io", RH=H((1.6, 0.45, -1.0), (0.0, 0.95, -0.3), (0, -0.3, -0.95)), spin=-720, hip=(0, -0.16, 0.05))
c.key(0.86, "out", RH=H((1.65, 0.2, -1.05), (0.1, 0.8, -0.6), (0, -0.6, -0.8)), hip=(0, -0.3, 0.02), spine=(3, -16, 2), spin=-735)
c.key(1.1, "io", spin=-720, **READY)
c.mark(0.2, "Whoosh").mark(0.48, "Whoosh").mark(0.82, "Catch")

# ------------------------------------------------------------------ greatsword on the back
c = clip("costas_sacar", 1.05, storage="back", weapon="greatsword", view="back", start="sheath", note="puxa por cima do ombro e o peso cai")
REST = dict(hip=(0, -0.1, 0), hiprot=(0, 0, 0), spine=(2, 0, 0), look=(0, 0, 0), LF=F(-0.6, 0, 10), RF=F(0.6, 0.05, -12),
            RH=H((1.52, -1.0, -0.08)), LH=H((-1.52, -1.0, -0.08)))
HEAVY = dict(hip=(0, -0.45, 0.05), hiprot=(6, -24, 0), spine=(8, -14, 4), look=(4, 0, 0), LF=F(-0.75, -0.65, 6), RF=F(0.85, 0.7, -40),
             RH=H((1.55, -0.55, -0.35), (0.35, 0.3, 0.9), (0.2, -0.9, 0.2)), LH=H((-1.2, 0.0, -0.85)))
c.key(0, **REST)
c.key(0.24, "out", hip=(0, -0.25, 0), hiprot=(4, 8, 0), spine=(8, 10, -8), look=(6, 0, 0), RH=S(pole=(1, 0.6, -0.5)), LH=H((-1.5, -0.35, -0.6)))
c.key(0.34, "io", hip=(0, -0.42, 0.03), spine=(4, 14, -10), RH=S(0.05, pole=(1, 0.6, -0.5)))
c.key(0.56, "in", hip=(0, 0.0, -0.05), hiprot=(0, 0, 0), spine=(-6, -4, 2), RH=S(0.75, pole=(1, 0.4, -0.6)), LH=H((-1.6, 0.2, 0.1)))
c.key(0.62, "lin", RH=H((1.1, 1.95, -0.1), (-0.15, 0.25, 0.95), (0.1, 0.95, -0.2), pole=(1, 0.2, -0.5)))
c.key(0.68, "lin", hip=(0, -0.3, -0.15), spine=(14, 6, 0), RH=H((1.0, 1.5, -1.6), (0.0, 0.95, -0.3), (0, -0.3, -0.95)), LF=F(-0.7, -0.8, 6), RF=F(0.8, 0.6, -36))
c.key(0.76, "out", hip=(0, -0.7, -0.1), hiprot=(12, 0, 0), spine=(24, 2, 0), RH=H((0.95, -0.8, -1.95), (0.1, -0.15, -0.98), (0, -0.98, 0.15)))
c.key(1.05, "io", **HEAVY)
c.mark(0.24, "Hold").mark(0.34, "Grab").mark(0.60, "Whoosh").mark(0.76, "Impact")

c = clip("costas_guardar", 1.0, storage="back", weapon="greatsword", view="back", note="gira por cima e encaixa nas costas")
c.key(0, **HEAVY)
c.key(0.22, "out", hip=(0, -0.2, 0), hiprot=(2, -10, 0), spine=(0, -14, 0), RH=H((1.5, 0.6, -1.25), (0.1, 0.75, -0.65), (0, -0.65, -0.75)))
c.key(0.34, "io", RH=H((1.0, 2.15, 0.0), (-0.1, 0.3, 0.95), (0.1, 0.95, -0.3), pole=(1, 0.2, -0.5)))
c.key(0.48, "io", hip=(0, -0.05, 0), hiprot=(0, 0, 0), spine=(-4, 6, -4), look=(4, 0, 0), RH=S(0.75, pole=(1, 0.4, -0.6)), LF=F(-0.6, 0, 10), RF=F(0.6, 0.05, -12))
c.key(0.66, "in", hip=(0, -0.3, 0), spine=(8, 12, -8), RH=S(0.0, pole=(1, 0.6, -0.5)))
c.key(0.74, "out", hip=(0, -0.34, 0), RH=S(0.0, pole=(1, 0.6, -0.5)))
c.key(1.0, "io", **REST)
c.mark(0.26, "Whoosh").mark(0.66, "Store").mark(0.66, "Click")

# ------------------------------------------------------------------ pistol
AIM = dict(hip=(0, -0.3, 0), hiprot=(2, -22, 0), spine=(4, 8, 0), look=(2, 0, 0), LF=F(-0.6, -0.5, 6), RF=F(0.7, 0.55, -34),
           RH=H((0.45, 0.72, -1.75), (0, 1, 0), (0, 0, -1)), LH=H((-0.05, 0.55, -1.5)))
COOL = dict(hip=(0, -0.12, 0), hiprot=(0, 0, 0), spine=(2, 0, 0), look=(0, 0, 0), LF=F(-0.65, 0, 12), RF=F(0.65, 0.05, -14),
            RH=H((1.55, -0.75, -0.2)), LH=H((-1.52, -1.0, -0.08)))
c = clip("pistola_sacar", 0.8, storage="holster", weapon="pistol", start="sheath", note="saque rapido com giro no dedo")
c.key(0, spin=0, **COOL)
c.key(0.13, "out", hip=(0, -0.3, 0), spine=(8, -10, 6), look=(4, 0, 0), RH=S(pole=(0.8, 0.2, 1)))
c.key(0.19, "io", RH=S(0.0, pole=(0.8, 0.2, 1)), spin=0)
c.key(0.30, "out", RH=H((1.45, 0.1, -0.75), (0, 0.9, 0.2), (0, 0.1, -1), pole=(0.6, -0.6, 1)), spine=(0, -8, 0), spin=0)
c.key(0.56, "lin", spin=-360, RH=H((1.4, 0.3, -0.9), (0, 0.9, 0.2), (0, 0.1, -1), pole=(0.6, -0.6, 1)))
c.key(0.72, "back", spin=-360, **AIM)
c.key(0.8, "io", spin=-360, **AIM)
c.mark(0.13, "Hold").mark(0.19, "Grab").mark(0.33, "Whoosh").mark(0.68, "Click")

c = clip("pistola_atirar", 0.34, storage="holster", weapon="pistol", note="coice em 1 quadro, volta com sobra")
c.key(0, **AIM)
c.key(0.035, "lin", RH=H((0.5, 1.05, -1.4), (0, 0.8, 0.6), (0, 0.6, -0.8)), LH=H((-0.1, 0.4, -1.35)), spine=(-4, 6, 0), hip=(0, -0.28, 0.08))
c.key(0.2, "out", RH=H((0.45, 0.69, -1.77), (0, 1, -0.05), (0, -0.05, -1)), spine=(5, 8, 0), hip=(0, -0.31, 0), LH=H((-0.05, 0.53, -1.52)))
c.key(0.34, "io", **AIM)
c.mark(0.0, "Fire").mark(0.12, "Cancel")

c = clip("pistola_guardar", 1.0, storage="holster", weapon="pistol", note="dois giros para tras e coldre")
c.key(0, spin=0, **AIM)
c.key(0.2, "io", RH=H((1.45, 0.1, -0.85), (0, 0.9, 0.2), (0, 0.1, -1), pole=(0.6, -0.6, 1)), spin=0, LH=H((-1.58, -0.9, -0.15)), spine=(0, -8, 0), hiprot=(0, -8, 0))
c.key(0.62, "io", RH=H((1.5, 0.0, -0.8), (0, 0.9, 0.2), (0, 0.1, -1), pole=(0.6, -0.6, 1)), spin=720)
c.key(0.80, "in", RH=S(pole=(0.8, 0.2, 1)), spin=720, spine=(6, -8, 5), hip=(0, -0.24, 0), hiprot=(0, 0, 0), look=(4, 0, 0), LF=F(-0.65, 0, 12), RF=F(0.65, 0.05, -14))
c.key(0.85, "io", RH=S(pole=(0.8, 0.2, 1)))
c.key(1.0, "io", spin=720, **COOL)
c.mark(0.24, "Whoosh").mark(0.80, "Store").mark(0.80, "Click")

# ------------------------------------------------------------------ magic, movement, presence
c = clip("conjurar_circulo", 1.5, weapon="none", view="left", note="junta energia, abre o circulo e empurra")
c.key(0, **REST)
c.key(0.3, "out", hip=(0, -0.45, 0.05), hiprot=(6, -10, 0), spine=(18, -6, 0), look=(12, 0, 0), RH=H((0.42, -0.25, -1.0)), LH=H((-0.42, -0.25, -1.0)),
      LF=F(-0.7, -0.35, 10), RF=F(0.75, 0.4, -24))
c.key(0.62, "io", hip=(0, -0.55, 0.1), spine=(22, -8, 0), RH=H((0.36, -0.3, -0.95)), LH=H((-0.36, -0.3, -0.95)))
c.key(0.86, "out", hip=(0, 0.0, 0), hiprot=(-4, 0, 0), spine=(-14, 0, 0), look=(-10, 0, 0), RH=H((1.75, 1.75, -0.35)), LH=H((-1.75, 1.75, -0.35)))
c.key(1.0, "in", spine=(-18, -10, 0), hip=(0, -0.05, 0.12), RH=H((1.95, 0.25, 1.05)), LH=H((-1.95, 0.7, -0.5)))
c.key(1.06, "lin", RH=H((2.1, 0.5, -0.45)))
c.key(1.12, "out", hip=(0, -0.5, -0.35), hiprot=(10, 10, 0), spine=(14, 12, 0), look=(2, 0, 0), RH=H((0.75, 0.75, -2.0)), LH=H((-1.85, -0.35, 0.45)),
      LF=F(-0.7, 0.7, 24, 0, 22), RF=F(0.6, -0.95, -4))
c.key(1.5, "out", hip=(0, -0.45, -0.32), spine=(12, 14, 0), RH=H((0.75, 0.8, -1.95)))
c.mark(0.3, "Charge").mark(0.86, "CircleOpen").mark(1.10, "Cast")

c = clip("dash", 0.42, weapon="none", view="side", note="corpo inclinado, pernas em tesoura")
c.key(0, **REST)
c.key(0.08, "out", hip=(0, -0.7, 0.1), hiprot=(14, 0, 0), spine=(14, 0, 0), RF=F(0.6, 0.35, -10), LF=F(-0.6, 0.1, 6))
c.key(0.16, "lin", hip=(0, -0.55, -0.25), hiprot=(38, 0, 0), spine=(16, 0, 0), look=(8, 0, 0), RH=H((1.5, -0.35, 1.1)), LH=H((-1.5, -0.35, 1.1)),
      LF=F(-0.45, 1.35, 4, 0.55, 65), RF=F(0.45, -0.75, -2, 0.5, 0))
c.key(0.3, "io", hip=(0, -0.6, -0.25), hiprot=(36, 0, 0), RH=H((1.5, -0.3, 1.15)), LH=H((-1.5, -0.3, 1.15)))
c.key(0.36, "io", RH=H((2.05, -0.3, 0.25)), LH=H((-2.05, -0.3, 0.25)))
c.key(0.42, "out", hip=(0, -0.4, 0), hiprot=(8, 0, 0), spine=(10, 0, 0), RH=H((1.6, -0.6, -0.4)), LH=H((-1.6, -0.6, -0.4)), LF=F(-0.6, 0.45, 8), RF=F(0.55, -0.55, -6))
c.mark(0.12, "DashStart").mark(0.34, "DashEnd")

c = clip("pouso_heroico", 1.4, weapon="none", note="cai, soco no chao, levanta a cabeca devagar")
c.key(0, hip=(0, 0.7, 0), hiprot=(-6, 0, 0), spine=(-8, 0, 0), look=(24, 0, 0), RH=H((1.9, 1.5, 0.1), pole=(1, 0, 0.4)), LH=H((-1.9, 0.9, 0.3), pole=(-1, -0.4, 0.4)),
      LF=F(-0.6, 0.4, 8, 1.2, 40), RF=F(0.6, -0.1, -6, 1.3, 25))
c.key(0.14, "in", hip=(0, -0.35, -0.05), hiprot=(10, 0, 0), spine=(18, 0, 0), RH=H((1.2, 0.3, -1.1)), LF=F(-0.75, 0.75, 12, 0.1, 45), RF=F(0.7, -0.6, -10, 0.05, 0))
c.key(0.2, "lin", hip=(0, -1.32, 0.05), hiprot=(14, 0, 0), spine=(34, 14, 0), look=(38, 0, 0), RH=H((0.75, -2.74, -1.3)), LH=H((-1.75, -0.2, 1.2), pole=(-1, 0.3, 0.6)),
      LF=F(-0.75, 0.95, 14, 0, 62), RF=F(0.95, -0.55, -20))
c.key(0.3, "out", hip=(0, -1.4, 0.05), spine=(37, 14, 0))
c.key(0.75, "io", hip=(0, -1.36, 0.05), spine=(35, 14, 0), look=(38, 0, 0))
c.key(1.05, "io", look=(2, 0, 0))
c.key(1.4, "io", hip=(0, -1.33, 0.05), look=(0, 0, 0))
c.mark(0.2, "Impact").mark(0.8, "LookUp")

c = clip("aura_flutuar", 3.0, weapon="none", loop=True, priority="Action", note="pose de aura: flutua, calmo, cabeca baixa")
c.key(0, hip=(0, 0.55, 0), hiprot=(-6, 0, 0), spine=(-6, 0, 0), look=(16, 0, 4), RH=H((1.75, -0.55, 0.05), pole=(1, 0, 0.6)), LH=H((-1.75, -0.55, 0.05), pole=(-1, 0, 0.6)),
      LF=F(-0.3, 0.3, 4, 0.55, 62), RF=F(0.32, 0.0, -4, 0.85, 50))
c.key(1.5, "io", hip=(0, 0.85, 0), spine=(-9, 0, 0), look=(13, 0, 6), RH=H((1.85, -0.2, 0.08), pole=(1, 0, 0.6)), LH=H((-1.85, -0.2, 0.08), pole=(-1, 0, 0.6)),
      LF=F(-0.3, 0.38, 4, 0.85, 66), RF=F(0.32, 0.04, -4, 1.2, 54))

# ------------------------------------------------------------------ katana: defence and movement
GUARD = dict(hip=(0, -0.42, 0.06), hiprot=(2, -24, 0), spine=(2, 6, 0), look=(6, 0, 0), LF=F(-0.62, -0.5, 4), RF=F(0.78, 0.72, -40),
             RH=H((0.95, 0.75, -1.25), (-0.93, 0.32, -0.18), (-0.1, 0.2, -0.97)), LH=H((-0.75, 0.75, -1.45)))
c = clip("bloquear", 1.6, loop=True, note="lamina atravessada, mao livre apoia o dorso")
c.key(0, **GUARD)
c.key(0.8, "io", hip=(0, -0.46, 0.06), spine=(4, 6, 0), RH=H((0.95, 0.7, -1.24), (-0.93, 0.32, -0.18), (-0.1, 0.2, -0.97)), LH=H((-0.75, 0.7, -1.44)))

c = clip("aparar", 0.55, note="desvia para fora e abre o rival; comeca no bloqueio")
c.key(0, **GUARD)
c.key(0.05, "lin", hip=(0, -0.5, 0.2), spine=(-6, 0, 0), RH=H((0.95, 0.72, -1.0), (-0.9, 0.38, 0.05), (0.0, 0.1, -0.97)), LH=H((-0.8, 0.72, -1.2)))
c.key(0.17, "out", hip=(0.05, -0.36, -0.12), hiprot=(2, -34, 0), spine=(2, -26, 4), RH=H((1.95, 1.15, -0.55), (-0.1, 0.75, -0.62), (0.75, 0.3, -0.5)), LH=H((-1.3, 0.1, -0.95)))
c.key(0.55, "io", **READY)
c.mark(0.02, "Clash").mark(0.08, "Whoosh").mark(0.24, "Cancel")

c = clip("atingido", 0.45, note="cabeca primeiro, tronco depois, recupera a guarda")
c.key(0, **READY)
c.key(0.05, "lin", look=(-26, 18, 8), spine=(-10, 10, 4), hip=(0, -0.3, 0.16), RH=H((1.2, -0.35, -0.85), (0.1, 0.55, -0.83), (0.2, -0.8, -0.5)), LH=H((-1.55, 0.2, -0.75)))
c.key(0.13, "out", look=(-14, 12, 6), spine=(-16, 12, 6), hip=(0.02, -0.42, 0.34), RF=F(0.78, 0.98, -44), RH=H((1.45, -0.4, -0.65), (0.25, 0.45, -0.86), (0.3, -0.8, -0.4)), LH=H((-1.75, 0.3, -0.45)))
c.key(0.45, "io", **READY)
c.mark(0.0, "Hurt").mark(0.28, "Cancel")

# Run: four poses per step (contact, down, pass, up). Feet land under the hips, the blade trails behind.
c = clip("correr_katana", 0.6, loop=True, priority="Movement", view="side", note="corrida baixa com a lamina para tras")
for t0, fwd, back, s in ((0.0, "RF", "LF", 1), (0.3, "LF", "RF", -1)):
    x, y = 0.38 * s, -0.38 * s
    c.key(t0, "lin", **{fwd: F(x, -1.05, 0, 0.06, -16), back: F(y, 1.05, 0, 0.35, 62)}, hip=(0, -0.42, -0.1), hiprot=(24, 9 * s, 0), spine=(10, -13 * s, 0), look=(4, 0, 0))
    c.key(t0 + 0.075, "lin", **{fwd: F(x, -0.35, 0, 0, 0), back: F(y, 1.1, 0, 0.95, 80)}, hip=(0, -0.56, -0.1), hiprot=(26, 4 * s, 0), spine=(12, -6 * s, 0))
    c.key(t0 + 0.15, "lin", **{fwd: F(x, 0.35, 0, 0.0, 12), back: F(y, 0.15, 0, 0.95, 50)}, hip=(0, -0.42, -0.1), hiprot=(24, 0, 0), spine=(10, 0, 0))
    c.key(t0 + 0.225, "lin", **{fwd: F(x, 0.85, 0, 0.05, 46), back: F(y, -0.7, 0, 0.75, 10)}, hip=(0, -0.28, -0.1), hiprot=(22, -5 * s, 0), spine=(9, 7 * s, 0))
c.key(0, RH=H((1.7, -0.75, 0.75), (0.32, 0.1, 0.94), (0.1, -0.95, 0.1)), LH=H((-1.55, -0.35, 0.65)))
c.key(0.3, "io", RH=H((1.7, -0.68, 0.6), (0.36, 0.16, 0.92), (0.1, -0.95, 0.15)), LH=H((-1.45, -0.2, -0.75)))
c.mark(0.02, "Step").mark(0.32, "Step")

c = clip("esquiva", 0.5, note="salto curto para tras, lamina protege a saida")
c.key(0, **READY)
c.key(0.07, "out", hip=(0, -0.75, -0.1), hiprot=(12, -14, 0), spine=(14, 0, 0), RH=H((0.8, -0.6, -1.45), (-0.16, 0.62, -0.77), (0.0, -0.75, -0.62)))
c.key(0.2, "out", hip=(0, 0.1, 0.35), hiprot=(-14, -18, 0), spine=(4, 2, 0), look=(4, 0, 0), LF=F(-0.6, -0.95, 4, 0.7, -10), RF=F(0.65, 0.2, -20, 0.75, 30),
      RH=H((0.95, 0.35, -0.95), (-0.5, 0.55, -0.67), (-0.3, -0.7, -0.6)), LH=H((-1.7, 0.1, 0.25)))
c.key(0.34, "in", hip=(0, -0.7, 0.1), hiprot=(10, -20, 0), spine=(12, 2, 0), LF=F(-0.65, -0.7, 4), RF=F(0.78, 0.75, -40), LH=H((-1.7, -0.3, -0.3)))
c.key(0.5, "io", **READY)
c.mark(0.08, "DashStart").mark(0.32, "DashEnd").mark(0.36, "Cancel")

# ------------------------------------------------------------------ greatsword: slower, both hands, whole body
STANCE = dict(hip=(0, -0.48, 0), hiprot=(6, -30, 0), spine=(8, 4, 0), look=(6, 0, 0), LF=F(-0.75, -0.75, 6), RF=F(0.9, 0.75, -46),
              RH=H((0.75, -0.55, -1.25), (0.3, 0.62, -0.72), (0.1, -0.74, -0.66)), LH=G(-0.6))
c = clip("espadao_idle", 2.8, loop=True, priority="Idle", weapon="greatsword", storage="back", note="duas maos, o peso puxa para baixo")
c.key(0, **STANCE)
c.key(1.4, "io", hip=(0.02, -0.57, 0.01), spine=(11, 3, 0), RH=H((0.77, -0.66, -1.23), (0.31, 0.58, -0.75), (0.1, -0.77, -0.62)))

c = clip("espadao_golpe_1", 1.05, weapon="greatsword", storage="back", note="varrida larga, o quadril puxa a lamina")
c.key(0, **STANCE)
c.key(0.32, "out", hip=(0.1, -0.62, 0.22), hiprot=(6, -52, 0), spine=(4, -40, 2), look=(4, 0, 0), RH=H((1.75, -0.1, 0.55), (0.62, 0.12, 0.78), (0.75, -0.2, -0.6)), LH=G(-0.6))
c.key(0.42, "io", hip=(0.1, -0.68, 0.24))
c.key(0.50, "in", hip=(0, -0.6, -0.1), hiprot=(8, -22, 0), spine=(8, -22, 0))
c.key(0.55, "lin", RH=H((1.15, 0.0, -1.65), (0.35, 0.02, -0.94), (-0.94, 0.0, -0.35)), LF=F(-0.75, -1.0, 6), hip=(0, -0.62, -0.25), hiprot=(10, 2, 0), spine=(10, 4, 0))
c.key(0.62, "out", hiprot=(10, 34, 0), spine=(10, 34, -3), RH=H((-1.0, 0.0, -1.55), (-0.96, 0.05, -0.1), (0.0, 0.1, 0.99)), RF=F(0.85, 0.6, -14, 0, 24))
c.key(0.78, "out", hiprot=(9, 44, 0), spine=(8, 42, -5), RH=H((-1.35, 0.1, -0.95), (-0.72, 0.12, 0.68), (0.65, 0.15, 0.7)))
c.key(1.05, "io", hiprot=(9, 40, 0), spine=(10, 38, -3))
c.mark(0.44, "Whoosh").mark(0.52, "Hit").mark(0.62, "HitEnd").mark(0.84, "Cancel")

c = clip("espadao_golpe_2", 1.2, weapon="greatsword", storage="back", note="ergue, segura e esmaga o chao")
c.key(0, hip=(0, -0.62, -0.25), hiprot=(9, 40, 0), spine=(10, 38, -3), look=(4, 0, 0), LF=F(-0.75, -1.0, 6), RF=F(0.85, 0.6, -14, 0, 24),
      RH=H((-1.35, 0.1, -0.95), (-0.72, 0.12, 0.68), (0.65, 0.15, 0.7)), LH=G(-0.6))
c.key(0.2, "io", hiprot=(4, 14, 0), spine=(0, 10, 0), RH=H((-0.5, 1.5, -1.45), (-0.55, 0.75, 0.36), (0.3, 0.6, -0.7)))
c.key(0.4, "out", hip=(0, -0.1, 0.05), hiprot=(-6, 0, 0), spine=(-16, 0, 0), look=(10, 0, 0), RH=H((0.45, 2.15, -0.4), (0.0, 0.35, 0.94), (0, 0.94, -0.35)), RF=F(0.7, 0.55, -20, 0, 34))
c.key(0.52, "io", hip=(0, -0.06, 0.1), spine=(-19, 0, 0))
c.key(0.60, "in", hip=(0, -0.35, -0.15), hiprot=(10, 0, 0), spine=(12, 0, 0), RH=H((0.3, 1.45, -2.0), (0.0, 0.8, -0.6), (0, -0.6, -0.8)))
c.key(0.66, "lin", hip=(0, -0.95, -0.3), hiprot=(22, 0, 0), spine=(30, 0, 0), look=(18, 0, 0), RH=H((0.3, -1.35, -2.35), (0.0, -0.08, -1), (0, -1, 0.08)), RF=F(0.75, 0.75, -26, 0, 30))
c.key(0.74, "out", hip=(0, -1.05, -0.3), spine=(33, 0, 0))
c.key(1.2, "io", **STANCE)
c.mark(0.54, "Whoosh").mark(0.62, "Hit").mark(0.66, "Impact").mark(0.72, "HitEnd").mark(0.95, "Cancel")

# ------------------------------------------------------------------ pistol
c = clip("pistola_idle", 2.2, loop=True, priority="Idle", storage="holster", weapon="pistol", note="mira respirando")
c.key(0, **AIM)
c.key(1.1, "io", hip=(0, -0.34, 0), spine=(5, 8, 0), RH=H((0.45, 0.67, -1.76), (0, 1, 0.02), (0, 0.02, -1)), LH=H((-0.05, 0.5, -1.51)))

c = clip("pistola_recarregar", 1.35, storage="holster", weapon="pistol", note="solta o pente com um giro de pulso, bate o novo, puxa o ferrolho")
c.key(0, **AIM)
c.key(0.16, "out", RH=H((0.75, 0.35, -1.25), (-0.55, 0.8, -0.1), (0.1, 0.15, -1)), LH=H((-0.95, -0.55, -0.8)), spine=(8, 2, 0), look=(16, -10, 0), hip=(0, -0.34, 0))
c.key(0.26, "snap", RH=H((0.9, 0.3, -1.2), (-0.9, 0.35, -0.1), (0.1, 0.1, -1)))                         # flick: the magazine flies out
c.key(0.5, "io", LH=H((-1.0, -0.95, -0.35)), RH=H((0.7, 0.35, -1.3), (-0.4, 0.88, -0.1), (0.0, 0.2, -1)))   # left hand to the belt
c.key(0.76, "io", LH=H((0.35, -0.45, -1.25)))
c.key(0.82, "snap", LH=H((0.55, -0.02, -1.3)), RH=H((0.7, 0.45, -1.3), (-0.35, 0.92, -0.1), (0.0, 0.2, -1)), spine=(4, 2, 0))
c.key(1.0, "io", LH=H((0.55, 0.75, -1.35)), RH=H((0.6, 0.45, -1.45), (-0.2, 0.97, 0), (0, 0.05, -1)), look=(8, -4, 0))
c.key(1.09, "out", LH=H((0.25, 0.7, -0.95)))
c.key(1.35, "back", **AIM)
c.mark(0.24, "MagOut").mark(0.82, "MagIn").mark(1.06, "SlideBack").mark(1.12, "Click").mark(1.2, "Cancel")
