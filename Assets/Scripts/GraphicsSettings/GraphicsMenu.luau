--!strict
-- An options menu: every control of the panel is a row named after a setting, and every
-- change comes here (through UiForward) as change(value, key). Each setting says how to read
-- what the game has now and how to apply a new value:
--
--   Graphics.*            the project's graphics settings (render scale, shadows, VSync…)
--   Screen.*, App.*       the window and the frame rate
--   the camera            anti-aliasing and MSAA are each camera's
--   entity.post_volume    post-processing effects are the volume's (AO, reflections, bloom…)
--
-- The menu starts from what the game has, so it shows the project's own settings.
local GraphicsMenu = GameScript()

GraphicsMenu.volume = Entity("Volume")
GraphicsMenu.sun = Entity("Light")

type Setting = {
	kind: "toggle" | "slider" | "dropdown",
	options: { string }?,
	get: (self: any) -> any,
	set: (self: any, value: any) -> (),
	show: ((value: any) -> string)?,
}

local function index_of(list: { string }, value: string): number
	for i, v in list do
		if v == value then
			return i
		end
	end
	return 1
end

local FPS = { 0, 30, 60, 120, 144, 240 }
local AA = { "None", "Fxaa", "Smaa", "Taa" }
local MSAA = { "Off", "X2", "X4", "X8" }
local UPSCALERS = { "Bilinear", "DittoSR", "Point" }
local SHADOWS = { "Off", "Low", "Medium", "High" }
local FILTERS = { "PerLight", "Hard", "Soft", "PCSS" }
local QUALITY = { "Low", "Medium", "High" }
local AO_MODES = { "Gtao", "Cortao" }
local TONEMAPPERS = { "None", "Neutral", "Agx", "Aces" }

local function percent(v: number): string
	return `{math.round(v * 100)} %`
end

local function meters(v: number): string
	return `{math.round(v)} m`
end

local function two(v: number): string
	return string.format("%.2f", v)
end

-- A post-processing effect turned on and off by a toggle.
local function effect_toggle(name: string): Setting
	return {
		kind = "toggle",
		get = function(self)
			return self:post()[name].enabled
		end,
		set = function(self, on)
			self:post()[name].enabled = on
		end,
	}
end

local SETTINGS: { [string]: Setting } = {
	fullscreen = {
		kind = "toggle",
		get = function(_)
			return Screen.fullscreen
		end,
		set = function(_, on)
			Screen.fullscreen = on
		end,
	},
	vsync = {
		kind = "toggle",
		get = function(_)
			return Graphics.vsync
		end,
		set = function(_, on)
			Graphics.vsync = on
		end,
	},
	fps_limit = {
		kind = "dropdown",
		get = function(_)
			return table.find(FPS, App.target_fps) or 1
		end,
		set = function(_, i)
			App.target_fps = FPS[i] or 0
		end,
	},
	render_scale = {
		kind = "slider",
		get = function(_)
			return Graphics.render_scale
		end,
		set = function(_, v)
			Graphics.render_scale = v
		end,
		show = percent,
	},
	-- The display's resolutions (its dropdown's options filled at start).
	resolution = {
		kind = "dropdown",
		get = function(self)
			return self._res_index or 1
		end,
		set = function(self, i)
			local r = self._resolutions and self._resolutions[i]
			if r then
				self._res_index = i
				Screen.set_resolution(r.width, r.height, Screen.fullscreen)
			end
		end,
	},
	upscaler = {
		kind = "dropdown",
		get = function(_)
			return index_of(UPSCALERS, Graphics.upscaler)
		end,
		set = function(_, i)
			Graphics.upscaler = UPSCALERS[i] :: any
		end,
	},
	sharpness = {
		kind = "slider",
		get = function(_)
			return Graphics.sharpness
		end,
		set = function(_, v)
			Graphics.sharpness = v
		end,
		show = two,
	},
	anti_aliasing = {
		kind = "dropdown",
		get = function(self)
			return index_of(AA, self:camera().anti_aliasing)
		end,
		set = function(self, i)
			self:camera().anti_aliasing = AA[i]
		end,
	},
	msaa = {
		kind = "dropdown",
		get = function(self)
			return index_of(MSAA, self:camera().msaa)
		end,
		set = function(self, i)
			self:camera().msaa = MSAA[i]
		end,
	},
	shadows = {
		kind = "dropdown",
		get = function(_)
			return index_of(SHADOWS, Graphics.shadows)
		end,
		set = function(_, i)
			Graphics.shadows = SHADOWS[i] :: any
		end,
	},
	shadow_distance = {
		kind = "slider",
		get = function(_)
			return Graphics.shadow_distance
		end,
		set = function(_, v)
			Graphics.shadow_distance = v
		end,
		show = meters,
	},
	shadow_cascades = {
		kind = "slider",
		get = function(_)
			return Graphics.shadow_cascades
		end,
		set = function(_, v)
			Graphics.shadow_cascades = v
		end,
		show = function(v)
			return tostring(math.round(v))
		end,
	},
	cascade_split = {
		kind = "slider",
		get = function(_)
			return Graphics.cascade_split
		end,
		set = function(_, v)
			Graphics.cascade_split = v
		end,
		show = two,
	},
	shadow_filtering = {
		kind = "dropdown",
		get = function(_)
			return index_of(FILTERS, Graphics.shadow_filtering)
		end,
		set = function(_, i)
			Graphics.shadow_filtering = FILTERS[i] :: any
		end,
	},
	shadow_softness = {
		kind = "slider",
		get = function(_)
			return Graphics.shadow_softness
		end,
		set = function(_, v)
			Graphics.shadow_softness = v
		end,
		show = two,
	},
	contact_shadows = {
		kind = "toggle",
		get = function(self)
			return self:sun_light().contact_shadows
		end,
		set = function(self, on)
			self:sun_light().contact_shadows = on
		end,
	},
	ambient_occlusion = {
		kind = "dropdown",
		get = function(self)
			local ao = self:post().ambient_occlusion
			return if ao.enabled then 1 + index_of(AO_MODES, ao.mode) else 1
		end,
		set = function(self, i)
			local ao = self:post().ambient_occlusion
			ao.enabled = i > 1
			if i > 1 then
				ao.mode = AO_MODES[i - 1]
			end
		end,
	},
	ao_quality = {
		kind = "dropdown",
		get = function(self)
			return index_of(QUALITY, self:post().ambient_occlusion.quality)
		end,
		set = function(self, i)
			self:post().ambient_occlusion.quality = QUALITY[i]
		end,
	},
	reflections = {
		kind = "dropdown",
		get = function(self)
			local r = self:post().reflections
			return if r.enabled then 1 + index_of(QUALITY, r.quality) else 1
		end,
		set = function(self, i)
			local r = self:post().reflections
			r.enabled = i > 1
			if i > 1 then
				r.quality = QUALITY[i - 1]
			end
		end,
	},
	reflection_probes = {
		kind = "toggle",
		get = function(_)
			return Graphics.reflection_probes
		end,
		set = function(_, on)
			Graphics.reflection_probes = on
		end,
	},
	global_illumination = effect_toggle("global_illumination"),
	bloom = effect_toggle("bloom"),
	bloom_intensity = {
		kind = "slider",
		get = function(self)
			return self:post().bloom.intensity
		end,
		set = function(self, v)
			self:post().bloom.intensity = v
		end,
		show = two,
	},
	tonemapper = {
		kind = "dropdown",
		get = function(self)
			local t = self:post().tonemapping
			return if t.enabled then index_of(TONEMAPPERS, t.mode) else 1
		end,
		set = function(self, i)
			local t = self:post().tonemapping
			t.enabled = true
			t.mode = TONEMAPPERS[i]
		end,
	},
	exposure = {
		kind = "slider",
		get = function(self)
			return self:post().exposure.compensation
		end,
		set = function(self, v)
			local e = self:post().exposure
			e.enabled = true
			e.compensation = v
		end,
		show = function(v)
			return string.format("%+.1f EV", v)
		end,
	},
	motion_blur = effect_toggle("motion_blur"),
	depth_of_field = effect_toggle("depth_of_field"),
	vignette = effect_toggle("vignette"),
	chromatic_aberration = effect_toggle("chromatic_aberration"),
	sharpening = effect_toggle("sharpening"),
	volumetric_fog = effect_toggle("volumetric_fog"),
	god_rays = effect_toggle("god_rays"),
	occlusion_culling = {
		kind = "toggle",
		get = function(_)
			return Graphics.occlusion_culling
		end,
		set = function(_, on)
			Graphics.occlusion_culling = on
		end,
	},
}

-- Quality presets: what each sets (the rest stays as it is).
local PRESETS: { [string]: { [string]: any } } = {
	Low = {
		render_scale = 0.6, upscaler = 2, sharpness = 0.6, anti_aliasing = 1, msaa = 1,
		shadows = 2, shadow_distance = 40, shadow_cascades = 1, shadow_filtering = 2, contact_shadows = false,
		ambient_occlusion = 1, reflections = 1, reflection_probes = false, global_illumination = false,
		bloom = false, motion_blur = false, depth_of_field = false, volumetric_fog = false, god_rays = false,
	},
	Medium = {
		render_scale = 0.8, upscaler = 2, sharpness = 0.6, anti_aliasing = 1, msaa = 1,
		shadows = 3, shadow_distance = 60, shadow_cascades = 2, shadow_filtering = 3, contact_shadows = false,
		ambient_occlusion = 3, ao_quality = 1, reflections = 2, reflection_probes = true,
		global_illumination = false, bloom = true, motion_blur = false, depth_of_field = false,
		volumetric_fog = false, god_rays = false,
	},
	High = {
		render_scale = 1, upscaler = 1, anti_aliasing = 3, msaa = 1,
		shadows = 4, shadow_distance = 90, shadow_cascades = 3, shadow_filtering = 1, contact_shadows = true,
		ambient_occlusion = 3, ao_quality = 2, reflections = 3, reflection_probes = true,
		global_illumination = false, bloom = true, motion_blur = false, volumetric_fog = true, god_rays = false,
	},
	Ultra = {
		render_scale = 1, upscaler = 1, anti_aliasing = 4, msaa = 3,
		shadows = 4, shadow_distance = 150, shadow_cascades = 4, shadow_filtering = 4, contact_shadows = true,
		ambient_occlusion = 3, ao_quality = 3, reflections = 4, reflection_probes = true,
		global_illumination = true, bloom = true, motion_blur = true, volumetric_fog = true, god_rays = true,
	},
}

function GraphicsMenu:post(): any
	return (self.volume :: Entity).post_volume
end

function GraphicsMenu:camera(): any
	return (self._camera :: Entity):get_component("Camera")
end

function GraphicsMenu:sun_light(): any
	return (self.sun :: Entity):get_component("Light")
end

function GraphicsMenu:start()
	self.volume = self.volume or Scene.find("Post Process Volume")
	self.sun = self.sun or Scene.find("Sun")
	self._camera = Camera.main()
	self._list = self.entity:find_descendant("List")
	self._stats = self.entity:find_descendant("Stats")
	self._preset = self.entity:find_descendant("Preset Name")
	self._frames, self._time, self._worst = 0, 0, 0
	self:_init_resolutions()
	-- The controls show what the game has now.
	self._defaults = {}
	for key, setting in SETTINGS do
		local value = setting.get(self)
		self._defaults[key] = value
		self:_show(key, value)
	end
	self:_set_preset_name("Project settings")
end

-- A row's control and value text, by the setting's key.
function GraphicsMenu:_row(key: string): Entity?
	return if self._list then self._list:find(key) else nil
end

-- Puts a value on its row's control and value text (without applying it).
function GraphicsMenu:_show(key: string, value: any)
	local row = self:_row(key)
	local setting = SETTINGS[key]
	if row == nil or setting == nil then
		return
	end
	local control = row:find("Control")
	if control then
		if setting.kind == "toggle" then
			control:get_component("UiToggle").is_on = value
		elseif setting.kind == "slider" then
			control:get_component("UiSlider").value = value
		else
			control:get_component("UiDropdown").value = value
		end
	end
	local text = row:find("Value")
	if text and setting.show then
		text:get_component("UiText").text = setting.show(value)
	end
end

-- Every control's change: UiForward calls it with the row's key.
function GraphicsMenu:change(value: any, key: string, _control: Entity)
	local setting = SETTINGS[key]
	if setting == nil then
		Log.warn("no setting called " .. key)
		return
	end
	if setting.get(self) == value then
		return -- what a preset or a reset just put on the control
	end
	setting.set(self, value)
	self:_show(key, value)
	self:_set_preset_name("Custom")
end

function GraphicsMenu:preset(_value: any, name: string)
	local values = PRESETS[name]
	if values == nil then
		return
	end
	for key, value in values do
		SETTINGS[key].set(self, value)
		self:_show(key, value)
	end
	self:_set_preset_name(name)
end

function GraphicsMenu:reset()
	for key, value in self._defaults do
		SETTINGS[key].set(self, value)
		self:_show(key, value)
	end
	self:_set_preset_name("Project settings")
end

function GraphicsMenu:_set_preset_name(name: string)
	if self._preset then
		self._preset:get_component("UiText").text = name
	end
end

-- ---- Resolution: the display's, as its dropdown's options ----

function GraphicsMenu:_init_resolutions()
	self._resolutions = Screen.resolutions()
	local now = Screen.resolution
	self._res_index = 1
	local options = {}
	for i, r in self._resolutions do
		if r.width == now.width and r.height == now.height then
			self._res_index = i
		end
		options[i] = `{r.width} × {r.height}  ·  {math.round(r.refresh_rate)} Hz`
	end
	if #options == 0 then
		-- No list (the editor's Game view, a run without a display): the view's own size.
		options[1] = `{math.round(Screen.width * Screen.dpi_scale)} × {math.round(Screen.height * Screen.dpi_scale)}  (window)`
	end
	local row = self:_row("resolution")
	local control = row and row:find("Control")
	if control then
		control:get_component("UiDropdown").options = options
	end
end

-- ---- What it costs: frames a second, the worst frame, the size drawn ----

function GraphicsMenu:update(_dt: number)
	local dt = Time.unscaled_dt
	self._frames += 1
	self._time += dt
	self._worst = math.max(self._worst, dt)
	if self._time >= 0.5 and self._stats then
		local fps = self._frames / self._time
		local scale = Graphics.render_scale
		local w = math.round(Screen.width * Screen.dpi_scale)
		local h = math.round(Screen.height * Screen.dpi_scale)
		self._stats:get_component("UiText").text = string.format(
			"<b>%d</b> fps  ·  %.1f ms  ·  worst %.1f ms\n%d × %d drawn at %d × %d  (%s)",
			math.round(fps), 1000 * self._time / self._frames, 1000 * self._worst,
			w, h, math.round(w * scale), math.round(h * scale), Graphics.upscaler
		)
		self._frames, self._time, self._worst = 0, 0, 0
	end
	-- Depth of field keeps what the camera looks at sharp.
	local orbit = self._camera and self._camera:get_component("OrbitCamera")
	if orbit then
		self:post().depth_of_field.focus_distance = orbit._distance
	end
end

return GraphicsMenu
