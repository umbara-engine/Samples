--!strict
-- A racing dashboard made entirely from this script with UI.*: a tachometer of arcs (UI.arc)
-- whose fill is a UI Line's trim, shift lights, pedal bars (filled images), a G-meter, a
-- scrolling speed trace (UI.add_point on a Data-space line), lap times and deltas, tyre
-- temperatures and a track map. A small simulation drives it: a car lapping a circuit of six
-- corners, braking for each, shifting through seven gears.
local Telemetry = GameScript()

Telemetry.accent = Color(0.62, 0.5, 1)

local MAX_RPM = 9000
local REDLINE = 7800
local SHIFT_UP = 8400
local GEAR_TOP = { 82, 122, 160, 198, 236, 272, 312 } -- km/h at the rev limit, per gear
local LAP = 3200 -- meters
-- The circuit's corners: where they start (m), how long they are, their speed (km/h) and
-- which way they turn.
local CORNERS = {
	{ at = 430, len = 90, kph = 95, dir = 1 },
	{ at = 920, len = 140, kph = 165, dir = -1 },
	{ at = 1380, len = 70, kph = 72, dir = 1 },
	{ at = 1760, len = 220, kph = 215, dir = -1 },
	{ at = 2330, len = 100, kph = 118, dir = 1 },
	{ at = 2800, len = 80, kph = 86, dir = -1 },
}
local BRAKE = 28 -- m/s², about 2.9 G
local CYAN = vector.create(0.35, 0.85, 1.0)
local WHITE = vector.create(1, 1, 1)
local RED = vector.create(1, 0.25, 0.25)
local GREEN = vector.create(0.35, 0.95, 0.5)

local function v3(x: number, y: number): vector
	return vector.create(x, y, 0)
end

local function mmss(t: number): string
	local m = math.floor(t / 60)
	return string.format("%d:%06.3f", m, t - m * 60)
end

-- ---- The simulation ----

-- The fastest the car may go at `d` meters and still make every corner ahead.
local function limit(d: number): (number, any)
	local best = 320 / 3.6
	local inside = nil
	for _, c in CORNERS do
		local vc = c.kph / 3.6
		for _, lap in { 0, LAP } do
			local start = c.at + lap
			if d >= start and d <= start + c.len then
				best = math.min(best, vc)
				inside = c
			elseif d < start then
				best = math.min(best, math.sqrt(vc * vc + 2 * BRAKE * 0.92 * (start - d)))
			end
		end
	end
	return best, inside
end

function Telemetry:_simulate(dt: number)
	local car = self._car
	local v = car.v
	local target, corner = limit(car.d + v * 0.15)
	local accel
	if car.shift > 0 then
		car.shift -= dt
		car.throttle, car.brake = 0, 0
		accel = -1.5
	elseif v > target + 1.5 then
		car.brake = math.clamp((v - target) / 4, 0.25, 1)
		car.throttle = 0
		accel = -BRAKE * car.brake
	else
		car.brake = 0
		-- Near the limit (a corner), only as much throttle as holds the speed.
		car.throttle = math.clamp(0.35 + (target - v) / 3, 0, 1)
		-- Power falls off with speed; drag rises with it.
		accel = car.throttle * math.min(11, 520 / math.max(v, 5)) - 0.0009 * v * v
	end
	v = math.max(v + accel * dt, 15)
	car.v = v
	car.d += v * dt
	local kph = v * 3.6
	-- The gearbox: up at the shift point, down when the revs fall low.
	local rpm = MAX_RPM * kph / GEAR_TOP[car.gear]
	if rpm > SHIFT_UP and car.gear < #GEAR_TOP then
		car.gear += 1
		car.shift = 0.07
	elseif car.gear > 1 and MAX_RPM * kph / GEAR_TOP[car.gear - 1] < 7600 and car.brake > 0 then
		car.gear -= 1
	end
	car.rpm = math.clamp(MAX_RPM * kph / GEAR_TOP[car.gear], 2600, MAX_RPM)
	-- Forces: braking and accelerating along, cornering across (corners made at 1.7 G).
	car.g_long = accel / 9.81
	if corner then
		local vc = corner.kph / 3.6
		local radius = vc * vc / (1.7 * 9.81)
		car.g_lat = corner.dir * (v * v / radius) / 9.81
	else
		car.g_lat = car.g_lat * math.exp(-dt * 6)
	end
	-- Tyres warm with work and cool along the straights; the outside ones work harder.
	for i, t in car.tyres do
		local front = i <= 2
		local left = i % 2 == 1
		local work = math.abs(car.g_lat) * (if (car.g_lat > 0) == left then 1.4 else 0.6)
			+ (if front then car.brake * 2.2 else car.throttle * 0.8)
		car.tyres[i] = t + (work * 3 - (t - 72) * 0.08) * dt
	end
	car.fuel = math.max(0, car.fuel - car.throttle * dt * 0.0016)
	-- Laps: their time, the best, and how far ahead or behind the best lap this one is.
	car.lap_time += dt
	local bin = math.floor((car.d % LAP) / 20) + 1
	car.this_lap[bin] = car.this_lap[bin] or car.lap_time
	if car.d >= LAP then
		car.d -= LAP
		car.last = car.lap_time
		if car.best == nil or car.lap_time < car.best then
			car.best = car.lap_time
			car.best_lap = car.this_lap
		end
		car.this_lap = {}
		car.lap_time = 0
		car.lap += 1
		-- The simulation's car is the same every lap: vary it a little.
		car.v *= 0.97 + math.random() * 0.04
	end
	if car.best_lap and car.best_lap[bin] then
		car.delta = car.lap_time - car.best_lap[bin]
	end
end

-- ---- Building the dashboard ----

function Telemetry:_panel(parent: Entity, props: { [string]: any }): Entity
	props.color = props.color or vector.create(0.04, 0.045, 0.06)
	props.alpha = props.alpha or 0.62
	props.corner_radius = props.corner_radius or 18
	props.effects = { background_blur = "Blur", blur_radius = 14, shadow = true, shadow_alpha = 0.45,
		shadow_softness = 24, outline = true, outline_color = WHITE, outline_alpha = 0.07, outline_width = 1,
		outline_position = "Inside" }
	return UI.image(parent, props)
end

function Telemetry:_label(parent: Entity, text: string, props: { [string]: any }): Entity
	props.text = text
	props.font_size = props.font_size or 16
	props.color = props.color or vector.create(0.62, 0.66, 0.74)
	props.align = props.align or "Left"
	props.character_spacing = props.character_spacing or 12
	return UI.text(parent, props)
end

function Telemetry:start()
	self._car = {
		d = 0, v = 150 / 3.6, gear = 4, rpm = 6000, shift = 0, throttle = 1, brake = 0, g_lat = 0, g_long = 0,
		tyres = { 82, 82, 79, 79 }, fuel = 0.82, lap = 1, lap_time = 0, last = nil, best = nil, delta = 0,
		this_lap = {}, best_lap = nil,
	}
	-- A lap run before the dashboard shows, so there's a best lap to compare with.
	for _ = 1, 60 * 90 do
		self:_simulate(1 / 60)
		if self._car.lap > 1 then
			break
		end
	end
	self._t = 0
	-- The engine heard: Engine.usynth on the car, at the simulation's revs and throttle.
	local car_entity = Scene.find("Car")
	self._engine = if car_entity then car_entity.audio else nil
	self._lift = 1
	local root = UI.canvas({ name = "Dashboard" })
	self:_build_tach(root)
	self:_build_pedals(root)
	self:_build_trace(root)
	self:_build_lap(root)
	self:_build_map(root)
	self:_build_tyres(root)
end

function Telemetry:_build_tach(root: Entity)
	local cl = UI.element(root, { name = "Tach", anchor = "bottom", position = v3(0, -20), size = v3(560, 430) })
	local c = v3(280, 250)
	local from, to = 135, 405
	local arc = UI.arc(c, 205, from, to, 96)
	UI.image(cl, { anchor = "stretch", color = vector.create(0.03, 0.035, 0.05), alpha = 0.55, corner_radius = 215,
		position = v3(0, 30), size = v3(-110, -100),
		effects = { background_blur = "Blur", blur_radius = 16, shadow = true, shadow_alpha = 0.5, shadow_softness = 30 } })
	UI.line(cl, { anchor = "stretch", space = "Pixels", points = arc, width = 22, color = WHITE, alpha = 0.08 })
	self._rpm_arc = UI.line(cl, { anchor = "stretch", space = "Pixels", points = arc, width = 22, round_caps = false,
		use_gradient = true,
		gradient = Maths.gradient({ { 0, CYAN }, { 0.7, WHITE }, { 0.86, vector.create(1, 0.75, 0.3) }, { 1, RED } } :: { { any } }),
		trim_end = 0.5 })
	local red_from = from + (to - from) * REDLINE / MAX_RPM
	UI.line(cl, { anchor = "stretch", space = "Pixels", points = UI.arc(c, 226, red_from, to, 24), width = 5, color = RED,
		round_caps = false })
	for k = 0, 9 do
		local a = math.rad(from + (to - from) * k / 9)
		local dir = v3(math.cos(a), math.sin(a))
		UI.line(cl, { anchor = "stretch", space = "Pixels", points = { c + dir * 178, c + dir * 192 }, width = 3,
			color = if k * 1000 >= REDLINE then RED else WHITE, alpha = 0.8, round_caps = false })
		local p = c + dir * 152
		UI.text(cl, { anchor = "top_left", pivot = v3(0.5, 0.5), position = p, size = v3(40, 30), text = tostring(k),
			font_size = 22, color = WHITE, alpha = 0.75 })
	end
	self._gear = UI.text(cl, { anchor = "top_left", pivot = v3(0.5, 0.5), position = c + v3(0, -30), size = v3(200, 140),
		text = "4", font_size = 132, effects = { glow = true, glow_color = self.accent, glow_alpha = 0.5, glow_size = 18 } })
	self._speed = UI.text(cl, { anchor = "top_left", pivot = v3(0.5, 0.5), position = c + v3(0, 72), size = v3(240, 60),
		text = "0", font_size = 54 })
	UI.text(cl, { anchor = "top_left", pivot = v3(0.5, 0.5), position = c + v3(0, 112), size = v3(200, 30),
		text = "KM/H", font_size = 16, character_spacing = 20, color = vector.create(0.62, 0.66, 0.74) })
	UI.text(cl, { anchor = "top_left", pivot = v3(0.5, 0.5), position = c + v3(0, 150), size = v3(200, 30),
		text = "× 1000 RPM", font_size = 14, character_spacing = 10, color = vector.create(0.62, 0.66, 0.74) })
	-- Shift lights over it: green, then yellow, red, and all flashing blue at the shift point.
	self._lights = {}
	for i = 1, 10 do
		local img = UI.image(cl, { anchor = "top", position = v3((i - 5.5) * 42, 0), size = v3(34, 12),
			corner_radius = 6, color = WHITE, alpha = 0.1 })
		table.insert(self._lights, img)
	end
end

function Telemetry:_build_pedals(root: Entity)
	local p = self:_panel(root, { name = "Pedals", anchor = "bottom_left", position = v3(24, -24), size = v3(560, 330) })
	self:_label(p, "PEDALS", { anchor = "top_left", position = v3(24, 16), size = v3(200, 24) })
	self._bars = {}
	for i, info in ({ { "THR", GREEN }, { "BRK", RED } } :: { { any } }) do
		local x = 24 + (i - 1) * 70
		UI.image(p, { anchor = "top_left", position = v3(x, 52), size = v3(46, 220), corner_radius = 10, color = WHITE,
			alpha = 0.08 })
		self._bars[i] = UI.image(p, { anchor = "top_left", position = v3(x, 52), size = v3(46, 220), corner_radius = 10,
			color = info[2], image_type = "Filled", fill_method = "Vertical", fill_origin = "Bottom", fill_amount = 0 })
		self:_label(p, info[1], { anchor = "top_left", position = v3(x - 4, 282), size = v3(60, 24), align = "Center",
			character_spacing = 6 })
	end
	-- The G-meter: rings at 1 and 2 G, and a dot for the forces now (with a short trail).
	local gx = 180
	local gm = UI.element(p, { anchor = "top_left", position = v3(gx, 40), size = v3(260, 260) })
	local mid = v3(130, 130)
	UI.line(gm, { anchor = "stretch", space = "Pixels", points = UI.circle(mid, 120, 64), width = 2, color = WHITE,
		alpha = 0.18, closed = true })
	UI.line(gm, { anchor = "stretch", space = "Pixels", points = UI.circle(mid, 60, 48), width = 1.5, color = WHITE,
		alpha = 0.12, closed = true, dash_length = 4, dash_gap = 6 })
	UI.line(gm, { anchor = "stretch", space = "Pixels", points = { v3(10, 130), v3(250, 130) }, width = 1, color = WHITE,
		alpha = 0.12 })
	UI.line(gm, { anchor = "stretch", space = "Pixels", points = { v3(130, 10), v3(130, 250) }, width = 1, color = WHITE,
		alpha = 0.12 })
	self._g_trail = UI.line(gm, { anchor = "stretch", space = "Pixels", points = {}, width = 3, color = self.accent,
		alpha = 0.6, smooth = true })
	self._g_dot = UI.image(gm, { anchor = "top_left", pivot = v3(0.5, 0.5), position = mid, size = v3(22, 22),
		corner_radius = 11, color = WHITE, effects = { glow = true, glow_color = self.accent, glow_size = 14 } })
	self._g_text = UI.text(p, { anchor = "top_left", position = v3(gx + 262, 60), size = v3(120, 200), text = "", wrap = false,
		font_size = 18, align = "Left", vertical_align = "Top" })
	self:_label(p, "G-FORCE", { anchor = "top_left", position = v3(gx + 262, 16), size = v3(120, 24) })
end

function Telemetry:_build_trace(root: Entity)
	local p = self:_panel(root, { name = "Trace", anchor = "bottom_right", position = v3(-24, -24), size = v3(600, 330) })
	self:_label(p, "SPEED  ·  THROTTLE  ·  BRAKE  —  LAST 12 S", { anchor = "top_left", position = v3(24, 16),
		size = v3(560, 24) })
	-- The chart's area: Data-space lines are cut at their rectangle, so older points scroll
	-- out of it.
	local chart = UI.element(p, { anchor = "stretch", position = v3(0, 22), size = v3(-48, -88) })
	local area = { anchor = "stretch" }
	for _, kph in { 100, 200, 300 } do
		local lineprops = table.clone(area)
		lineprops.space = "Data"
		lineprops.data_min = v3(0, 0)
		lineprops.data_max = v3(1, 330)
		lineprops.points = { v3(0, kph), v3(1, kph) }
		lineprops.width = 1
		lineprops.color = WHITE
		lineprops.alpha = 0.1
		lineprops.dash_length = 4
		lineprops.dash_gap = 6
		UI.line(chart, lineprops)
		UI.text(p, { anchor = "top_right", position = v3(-26, 54 + (330 - kph) / 330 * 242 - 14), size = v3(60, 20),
			text = tostring(kph), font_size = 13, align = "Right", color = WHITE, alpha = 0.35 })
	end
	local function trace(color: vector, width: number, fill: boolean, max: number): Entity
		local props = table.clone(area)
		props.space = "Data"
		props.data_min = v3(0, 0)
		props.data_max = v3(12, max)
		props.points = {}
		props.width = width
		props.color = color
		props.smooth = true
		if fill then
			props.fill = "Below"
			props.fill_color = color
			props.fill_alpha = 0.14
		end
		return UI.line(chart, props)
	end
	self._throttle_trace = trace(GREEN, 1.5, false, 1.05)
	self._brake_trace = trace(RED, 1.5, false, 1.05)
	self._speed_trace = trace(CYAN, 2.5, true, 330)
end

function Telemetry:_build_lap(root: Entity)
	local p = self:_panel(root, { name = "Lap", anchor = "top_left", position = v3(808, 24), size = v3(744, 110) })
	self:_label(p, "LAP", { anchor = "top_left", position = v3(28, 16), size = v3(100, 22) })
	self._lap = UI.text(p, { anchor = "top_left", position = v3(28, 40), size = v3(100, 50), text = "1", font_size = 40,
		align = "Left" })
	self:_label(p, "TIME", { anchor = "top_left", position = v3(130, 16), size = v3(200, 22) })
	self._time = UI.text(p, { anchor = "top_left", position = v3(130, 40), size = v3(250, 50), text = "",
		font_size = 40, align = "Left" })
	self:_label(p, "BEST", { anchor = "top_left", position = v3(390, 16), size = v3(160, 22) })
	self._best = UI.text(p, { anchor = "top_left", position = v3(390, 46), size = v3(160, 40), text = "–", font_size = 26,
		align = "Left" })
	self:_label(p, "DELTA", { anchor = "top_left", position = v3(570, 16), size = v3(150, 22) })
	self._delta = UI.text(p, { anchor = "top_left", position = v3(570, 46), size = v3(160, 40), text = "", font_size = 26,
		align = "Left" })
	self._progress = UI.image(p, { anchor = "stretch_bottom", position = v3(0, -10), size = v3(-56, 4), corner_radius = 2,
		color = self.accent, image_type = "Filled", fill_method = "Horizontal", fill_amount = 0 })
end

-- The track map's outline: a closed curve, and where along it a share of the lap is.
local function track_point(t: number): vector
	local a = t * math.pi * 2
	local x = math.cos(a) * (1 + 0.28 * math.cos(3 * a)) + 0.15 * math.sin(2 * a)
	local y = math.sin(a) * (0.62 + 0.18 * math.sin(2 * a))
	return v3(150 + x * 118, 105 + y * 120)
end

function Telemetry:_build_map(root: Entity)
	local p = self:_panel(root, { name = "Map", anchor = "top_right", position = v3(-24, 24), size = v3(320, 270) })
	self:_label(p, "TRACK", { anchor = "top_left", position = v3(22, 14), size = v3(200, 22) })
	local pts = {}
	for i = 0, 119 do
		pts[i + 1] = track_point(i / 120)
	end
	local area = UI.element(p, { anchor = "stretch", position = v3(0, 18), size = v3(-20, -56) })
	UI.line(area, { anchor = "stretch", space = "Pixels", points = pts, closed = true, width = 12, color = WHITE, alpha = 0.08 })
	UI.line(area, { anchor = "stretch", space = "Pixels", points = pts, closed = true, width = 3, color = WHITE, alpha = 0.6 })
	self._map_dot = UI.image(area, { anchor = "top_left", pivot = v3(0.5, 0.5), position = pts[1], size = v3(18, 18),
		corner_radius = 9, color = self.accent, effects = { glow = true, glow_color = self.accent, glow_size = 12 } })
end

function Telemetry:_build_tyres(root: Entity)
	local p = self:_panel(root, { name = "Tyres", anchor = "top_right", position = v3(-24, 310), size = v3(320, 300) })
	self:_label(p, "TYRES  °C", { anchor = "top_left", position = v3(22, 14), size = v3(200, 22) })
	self._tyres = {}
	for i = 1, 4 do
		local col = (i - 1) % 2
		local row = math.floor((i - 1) / 2)
		local box = UI.image(p, { anchor = "top_left", position = v3(60 + col * 120, 52 + row * 104), size = v3(80, 88),
			corner_radius = 14, color = GREEN })
		local t = UI.text(box, { anchor = "stretch", text = "", font_size = 22, color = vector.create(0.05, 0.05, 0.07) })
		self._tyres[i] = { box = box, text = t }
	end
	self:_label(p, "FUEL", { anchor = "top_left", position = v3(22, 262), size = v3(80, 22) })
	UI.image(p, { anchor = "top_left", position = v3(100, 266), size = v3(196, 12), corner_radius = 6, color = WHITE, alpha = 0.1 })
	self._fuel = UI.image(p, { anchor = "top_left", position = v3(100, 266), size = v3(196, 12), corner_radius = 6,
		color = vector.create(1, 0.75, 0.3), image_type = "Filled", fill_amount = 0.8 })
end

-- ---- Every frame ----

local function set_text(e: Entity?, text: string)
	if e then
		local t = e:get_component("UI Text")
		if t.text ~= text then
			t.text = text
		end
	end
end

local function tyre_color(t: number): vector
	-- Blue cold, green in the window (80–100 °C), red hot.
	if t < 80 then
		local k = math.clamp((t - 60) / 20, 0, 1)
		return vector.create(0.3, 0.55 + 0.4 * k, 1 - 0.5 * k)
	end
	local k = math.clamp((t - 100) / 20, 0, 1)
	return vector.create(0.35 + 0.65 * k, 0.95 - 0.65 * k, 0.5 - 0.25 * k)
end

function Telemetry:update(dt: number)
	self:_simulate(dt)
	local car = self._car
	self._t += dt
	if self._engine then
		self._engine:set("rpm", car.rpm)
		self._engine:set("throttle", car.throttle)
		-- Off the throttle at high revs (a braking zone): a pop from the exhaust.
		if self._lift > 0.6 and car.throttle < 0.2 and car.rpm > 6500 then
			self._engine:trigger("backfire")
		end
		self._lift = car.throttle
	end
	local kph = car.v * 3.6
	self._rpm_arc:get_component("UI Line").trim_end = car.rpm / MAX_RPM
	set_text(self._gear, tostring(car.gear))
	set_text(self._speed, tostring(math.round(kph)))
	-- Shift lights.
	local lit = math.clamp((car.rpm - 5200) / (SHIFT_UP - 5200), 0, 1) * 10
	local flash = car.rpm >= SHIFT_UP - 150 and (self._t * 12) % 2 < 1
	for i, img in self._lights do
		local c = img:get_component("UI Image")
		if flash then
			c.color = vector.create(0.4, 0.5, 1)
			c.alpha = 1
		elseif i <= lit then
			c.color = if i <= 4 then GREEN elseif i <= 7 then vector.create(1, 0.85, 0.2) else RED
			c.alpha = 1
		else
			c.color = WHITE
			c.alpha = 0.1
		end
	end
	-- Pedals and forces.
	self._bars[1]:get_component("UI Image").fill_amount = car.throttle
	self._bars[2]:get_component("UI Image").fill_amount = car.brake
	local g = v3(130 + math.clamp(car.g_lat, -2, 2) * 60, 130 - math.clamp(car.g_long, -3, 2) * 40)
	self._g_dot:get_component("UI Rect").position = g
	UI.add_point(self._g_trail, g, 40)
	set_text(self._g_text, string.format("<mspace=0.6em>LAT  %.2f\nLONG %+.2f", math.abs(car.g_lat), car.g_long) .. "</mspace>")
	-- The traces scroll: the window's last 12 seconds.
	UI.add_point(self._speed_trace, v3(self._t, kph), 900)
	UI.add_point(self._throttle_trace, v3(self._t, car.throttle), 900)
	UI.add_point(self._brake_trace, v3(self._t, car.brake), 900)
	for _, line in { self._speed_trace, self._throttle_trace, self._brake_trace } do
		local l = line:get_component("UI Line")
		l.data_min = v3(self._t - 12, 0)
		l.data_max = v3(self._t, l.data_max.y)
	end
	-- The lap.
	set_text(self._lap, tostring(car.lap))
	set_text(self._time, `<mspace=0.6em>{mmss(car.lap_time)}</mspace>`)
	set_text(self._best, if car.best then `<mspace=0.6em>{mmss(car.best)}</mspace>` else "–")
	local d = car.delta
	set_text(self._delta, string.format("<color=%s><mspace=0.6em>%+.3f</mspace></color>",
		if d <= 0 then "#5ef08a" else "#ff5a5a", d))
	self._progress:get_component("UI Image").fill_amount = car.d / LAP
	self._map_dot:get_component("UI Rect").position = track_point(car.d / LAP)
	for i, t in car.tyres do
		local tyre = self._tyres[i]
		tyre.box:get_component("UI Image").color = tyre_color(t)
		set_text(tyre.text, tostring(math.round(t)))
	end
	self._fuel:get_component("UI Image").fill_amount = car.fuel
end

return Telemetry
