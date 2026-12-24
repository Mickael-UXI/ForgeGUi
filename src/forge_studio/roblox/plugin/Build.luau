--!strict
-- Makes instances from a description: { class, name, props, attributes, tags, children, id }.
-- What a property does not take is skipped and told, so that one mistake does not stop the rest.

local CollectionService = game:GetService("CollectionService")

local Values = require(script.Parent.Values)

local Build = {}

export type Node = {
	class: string,
	name: string?,
	id: string?,
	props: { [string]: any }?,
	attributes: { [string]: any }?,
	tags: { string }?,
	children: { Node }?,
}
export type Made = { instance: Instance, sources: { [Instance]: string }, notes: { string } }

local MOST_NOTES = 20

-- Everything but the code of scripts, which only takes long texts once the script is in the game.
function Build.make(node: Node): Made
	local notes: { string } = {}
	local sources: { [Instance]: string } = {}
	local byId: { [string]: Instance } = {}
	local later: { { instance: Instance, property: string, id: string } } = {}

	local function note(text: string)
		if #notes < MOST_NOTES then
			table.insert(notes, text)
		end
	end

	local function set(instance: Instance, property: string, value: any)
		if property == "Source" and instance:IsA("LuaSourceContainer") then
			sources[instance] = value
			return
		elseif property == "Parent" or property == "Name" then
			return -- the place of a node in the description says both
		elseif Values.isRef(value) then
			table.insert(later, { instance = instance, property = property, id = value.v[1] })
			return
		end
		local target = instance :: any
		local ok, problem = pcall(function()
			local known, now = pcall(function()
				return target[property]
			end)
			target[property] = Values.read(value, if known then now else nil)
		end)
		if not ok then
			note(`{instance.Name}.{property}: {problem}`)
		end
	end

	local function make(one: Node): Instance?
		local ok, made = pcall(Instance.new, one.class :: any)
		if not ok then
			note(`there is no {one.class} to be made`)
			return nil
		end
		local instance = made :: Instance
		if one.name then
			instance.Name = one.name
		end
		if one.id then
			byId[one.id] = instance
		end
		-- The shape first: it changes what the size means.
		local props: { [string]: any } = one.props or {}
		if props.Shape ~= nil then
			set(instance, "Shape", props.Shape)
		end
		for property, value in props do
			if property ~= "Shape" then
				set(instance, property, value)
			end
		end
		for name, value in one.attributes or {} do
			local fine, problem = pcall(function()
				instance:SetAttribute(name, Values.read(value, nil) :: any)
			end)
			if not fine then
				note(`{instance.Name}, attribute {name}: {problem}`)
			end
		end
		for _, tag in one.tags or {} do
			CollectionService:AddTag(instance, tag)
		end
		for _, child in one.children or {} do
			local below = make(child)
			if below then
				below.Parent = instance
			end
		end
		return instance
	end

	local instance = make(node)
	if not instance then
		error(notes[1] or "nothing was made", 0)
	end
	for _, one in later do
		local target = byId[one.id]
		local owner = one.instance :: any
		local ok = target ~= nil and pcall(function()
			owner[one.property] = target
		end)
		if not ok then
			note(`{one.instance.Name}.{one.property} has nothing to point to`)
		end
	end
	return { instance = instance, sources = sources, notes = notes }
end

return Build
