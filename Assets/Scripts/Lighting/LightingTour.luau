--!strict
-- The lighting sample's guide: buttons fly the camera between stations, each showing a part
-- of the lighting (its text says what), and the controls change lights, materials and
-- volumes as the game runs.
local LightingTour = GameScript()

type Station = { title: string, text: string, target: vector, distance: number, yaw: number, pitch: number }

local STATIONS: { [string]: Station } = {
	overview = {
		title = "Overview",
		text = "Six corners of one scene, lit at dusk by the sun (a directional light whose angle also moves the procedural sky). Pick a station, or drag to look around.",
		target = vector.create(0, 1, 0), distance = 34, yaw = 20, pitch = 38,
	},
	point = {
		title = "Point lights",
		text = "Three coloured point lights circle a statue, each casting soft shadows (six shadow views per light): where two overlap, their colours mix.",
		target = vector.create(-14, 1.3, 0), distance = 8.5, yaw = -35, pitch = 18,
	},
	spot = {
		title = "Spot light and PCSS shadows",
		text = "A spot light through a turning lattice. PCSS shadows are sharp where they touch what casts them and soften further away; contact shadows add the small ones.",
		target = vector.create(-5, 1, -10), distance = 9, yaw = 25, pitch = 24,
	},
	area = {
		title = "Area light",
		text = "A rectangle of light, as from a softbox: soft light from its exact shape, and long rectangular highlights on glossy and metal surfaces.",
		target = vector.create(5, 1, -10), distance = 8, yaw = -15, pitch = 16,
	},
	emission = {
		title = "Emission and bloom",
		text = "Emissive materials glow above 1 and bloom spreads them. Pulse.luau sets each renderer's emission_intensity alone, without touching the shared material.",
		target = vector.create(14, 1.6, 0), distance = 9, yaw = -40, pitch = 10,
	},
	reflections = {
		title = "Reflections",
		text = "A planar reflection makes the pool a mirror; a reflection probe, captured at start, gives the chrome its surroundings; screen-space reflections add what's on screen.",
		target = vector.create(5, 0.8, 10), distance = 9.5, yaw = 25, pitch = 20,
	},
	fog = {
		title = "Fog and volumes",
		text = "Volumetric fog lit by the sun through the pergola's beams. Under it, a local volume (the box) grades the image cold and closes it in: only while the camera is inside.",
		target = vector.create(-5, 1.6, 10), distance = 3.5, yaw = 200, pitch = 6,
	},
}

LightingTour.sun = Entity("Light")
LightingTour.volume = Entity("Volume")
LightingTour.booth = Entity("Volume")

function LightingTour:start()
	self.sun = self.sun or Scene.find("Sun")
	self.volume = self.volume or Scene.find("Post Process Volume")
	self.booth = self.booth or Scene.find("Cold Booth")
	self._camera = Camera.main()
	self._orbit = self._camera and self._camera:get_component("OrbitCamera")
	self._ui = self.entity
	-- The sliders' values as the scene starts them, shown and applied.
	for _, key in { "time", "area", "emission", "booth" } do
		local row = self._ui:find_descendant(key)
		local slider = row and row:find("Control")
		if slider then
			self:change(slider:get_component("UiSlider").value, key)
		end
	end
	self:go(nil, "overview")
end

function LightingTour:go(_value: any, name: string)
	local s = STATIONS[name]
	if s == nil then
		return
	end
	if self._orbit then
		self._orbit:fly_to(s.target, s.distance, s.yaw, s.pitch)
	end
	local title = self._ui:find_descendant("Station Title")
	local text = self._ui:find_descendant("Station Text")
	if title then
		title:get_component("UiText").text = s.title
	end
	if text then
		text:get_component("UiText").text = s.text
	end
end

-- The sun's height over the day (0 sunrise, 0.5 noon, 1 sunset): its angle, colour and
-- strength. The procedural sky follows the first directional light by itself.
function LightingTour:_apply_time()
	local t = self._time_of_day
	local elevation = math.sin(t * math.pi) * 62 + 2
	local warm = 1 - math.sin(t * math.pi)
	local sun = (self.sun :: Entity)
	sun.transform.rotation = vector.create(-elevation, -60 + t * 120, 0)
	local light = sun:get_component("Light")
	light.color = vector.create(1, 0.92 - 0.35 * warm, 0.82 - 0.55 * warm)
	light.intensity = 0.35 + 1.4 * math.sin(t * math.pi)
end

local function named_light(name: string): any
	local e = Scene.find(name)
	return e and e:get_component("Light")
end

function LightingTour:change(value: any, key: string)
	local post = (self.volume :: Entity).post_volume
	if key == "time" then
		self._time_of_day = value
		self:_apply_time()
	elseif key == "sun" then
		(self.sun :: Entity):get_component("Light").enabled = value
	elseif key == "orbit" then
		local ring = Scene.find("Light Ring")
		if ring then
			ring:get_component("Spin").enabled = value
		end
	elseif key == "spot_shadows" then
		named_light("Spot").shadows = ({ "None", "Hard", "Soft", "Pcss" })[value]
	elseif key == "area" then
		named_light("Area Light").intensity = value
		local panel = Scene.find("Softbox")
		if panel then
			panel.renderer:set_float("emission_intensity", value * 1.5)
		end
	elseif key == "emission" then
		for _, pulse in Scene.find_objects("Pulse") do
			pulse.scale = value
		end
	elseif key == "bloom" then
		post.bloom.enabled = value
	elseif key == "fog" then
		post.volumetric_fog.enabled = value
	elseif key == "distance_fog" then
		-- The scene's own fog (Window > Lighting), not the volume's.
		Lighting.fog = value
	elseif key == "probes" then
		Graphics.reflection_probes = value
	elseif key == "planar" then
		local pool = Scene.find("Pool")
		if pool then
			pool:get_component("Planar Reflection").enabled = value
		end
	elseif key == "ssr" then
		post.reflections.enabled = value
	elseif key == "booth" then
		(self.booth :: Entity):get_component("Volume").weight = value
	end
	local row = self._ui:find_descendant(key)
	local shown = row and row:find("Value")
	if shown and type(value) == "number" then
		shown:get_component("UiText").text = if key == "time"
			then string.format("%02d:%02d", 6 + math.floor(value * 12), math.floor((value * 12 % 1) * 60))
			else string.format("%.2f", value)
	end
end

return LightingTour
