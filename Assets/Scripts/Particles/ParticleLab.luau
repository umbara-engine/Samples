--!strict
-- The particles sample: each effect is a group of Particle Systems (fire is flames, smoke and
-- embers), played and stopped from the panel. A script launches the fireworks: each rocket
-- is one particle emitted with its own velocity, and its system's sub-emitter bursts where
-- it dies. The campfire's light flickers with the flames.
local ParticleLab = GameScript()

ParticleLab.launch_every = Field(0.7, { tooltip = "Seconds between rockets while the fireworks play" })

local GROUPS = { "Campfire", "Fountain", "Fireworks", "Portal", "Grinder", "Dust" }

function ParticleLab:start()
	self._fireworks = true
	self._next_rocket = 0.5
	self._paused = false
	self._rockets = {}
	local fw = Scene.find("Fireworks")
	if fw then
		for _, child in fw.children do
			if child:get_component("Particle System") then
				table.insert(self._rockets, child)
			end
		end
	end
	self._fire_light = Scene.find("Fire Light")
	self._stats = self.entity:find_descendant("Stats")
	self._stat_time = 0
end

-- Every Particle System in a group (its children, and theirs: sub-emitters included).
local function systems(group: Entity, out: { Entity }?): { Entity }
	local list = out or {}
	for _, child in group.children do
		if child:get_component("Particle System") then
			table.insert(list, child)
		end
		systems(child, list)
	end
	return list
end

function ParticleLab:toggle(on: boolean, name: string)
	if name == "pause" then
		self._paused = on
		for _, g in GROUPS do
			local group = Scene.find(g)
			if group then
				for _, e in systems(group) do
					if on then
						e.particles:pause()
					else
						e.particles:resume()
					end
				end
			end
		end
		return
	end
	local group = Scene.find(name)
	if group == nil then
		return
	end
	if name == "Fireworks" then
		self._fireworks = on -- its rockets are launched by this script
		return
	end
	for _, e in systems(group) do
		local ps = e:get_component("Particle System")
		-- Sub-emitters (no rate, not played on start) only make what they're given.
		if ps and ps.play_on_start then
			if on then
				e.particles:play()
			else
				e.particles:stop()
			end
		end
	end
	if name == "Campfire" and self._fire_light then
		self._fire_light:get_component("Light").enabled = on
	end
end

function ParticleLab:sparks()
	local grinder = Scene.find("Sparks")
	if grinder then
		grinder.particles:emit(150)
	end
end

function ParticleLab:launch()
	local n = #self._rockets
	if n == 0 then
		return
	end
	local rocket = self._rockets[math.random(1, n)]
	local up = vector.create(math.random() * 4 - 2, 15 + math.random() * 5, math.random() * 4 - 2)
	rocket.particles:emit(1, { velocity = up })
end

function ParticleLab:change(value: any, key: string)
	if key == "noise" then
		for _, name in { "Flames", "Smoke", "Embers" } do
			local e = Scene.find(name)
			local ps = e and e:get_component("Particle System")
			if ps then
				ps.noise.strength = value * (if name == "Embers" then 3 else 1)
			end
		end
	end
end

function ParticleLab:update(dt: number)
	if self._fireworks and not self._paused then
		self._next_rocket -= dt
		if self._next_rocket <= 0 then
			self._next_rocket = self.launch_every * (0.6 + math.random() * 0.8)
			self:launch()
		end
	end
	-- The fire's light flickers: two waves and a little noise.
	local light = self._fire_light and self._fire_light:get_component("Light")
	if light and light.enabled then
		local t = Time.time
		light.intensity = 4 + math.sin(t * 13) * 0.6 + math.sin(t * 7.3) * 0.8 + math.random() * 0.5
	end
	self._stat_time += Time.unscaled_dt
	if self._stat_time > 0.25 and self._stats then
		self._stat_time = 0
		local total = 0
		for _, g in GROUPS do
			local group = Scene.find(g)
			if group then
				for _, e in systems(group) do
					total += e.particles.count
				end
			end
		end
		self._stats:get_component("UiText").text =
			`<b>{total}</b> particles alive, moved and drawn on the GPU  (sub-emitters' not counted)`
	end
end

return ParticleLab
