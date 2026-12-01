--!strict
-- The synthesizer's panel: every knob is a parameter of Lead.usynth, moved with
-- self.audio:set(name, value) on the entity whose Audio Source plays it; a note sets `freq`,
-- opens `gate` and fires the `note` event (self.audio:trigger), which restarts the envelopes.
--
-- Play it with the on-screen keys or the computer's (A W S E D F T G Y H U J K: an octave
-- from C; Z and X change the octave). The arpeggiator plays the held notes (or a chord
-- progression when none are held), with a kick and a hi-hat: two more synths, played once
-- each hit with Audio.play_clip and their own parameters.
local SynthPanel = GameScript()

SynthPanel.synth = Entity("AudioSource")
SynthPanel.kick = AudioClip()
SynthPanel.hat = AudioClip()
SynthPanel.accent = Color(1, 0.42, 0.72)

type Control = {
	param: string?, -- the synth's parameter it sets, if it sets one
	default: number,
	map: ((v: number) -> number)?, -- from the control's value to the parameter's
	show: ((v: number) -> string)?,
}

local function hz(v: number): string
	return if v >= 1000 then string.format("%.1f kHz", v / 1000) else `{math.round(v)} Hz`
end

local function cutoff(v: number): number
	return 40 * 2 ^ (v * 8.4) -- 40 Hz to 13.5 kHz, evenly in octaves
end

local function lfo_rate(v: number): number
	return 0.05 * 2 ^ (v * 8.6) -- 0.05 to 20 Hz
end

local function sample_rate(v: number): number
	return 1000 * 48 ^ v -- 1 to 48 kHz
end

local function pct(v: number): string
	return `{math.round(v * 100)} %`
end

local function secs(v: number): string
	return if v < 1 then `{math.round(v * 1000)} ms` else string.format("%.2f s", v)
end

local CONTROLS: { [string]: Control } = {
	sine = { param = "sine", default = 0, show = pct },
	saw = { param = "saw", default = 0.8, show = pct },
	square = { param = "square", default = 0, show = pct },
	tri = { param = "tri", default = 0, show = pct },
	sub = { param = "sub", default = 0.3, show = pct },
	noise = { param = "noise", default = 0, show = pct },
	pw = { param = "pw", default = 0.5, show = pct },
	detune = { param = "detune", default = 12, show = function(v)
		return `{math.round(v)} ct`
	end },
	fmode = { param = "fmode", default = 1, map = function(i)
		return i - 1
	end },
	cutoff = { param = "cutoff", default = 0.6, map = cutoff, show = function(v)
		return hz(cutoff(v))
	end },
	res = { param = "res", default = 0.35, show = pct },
	fenv = { param = "fenv", default = 0.4, show = function(v)
		return string.format("%.1f oct", v * 4)
	end },
	lfo_rate = { param = "lfo_rate", default = 0.45, map = lfo_rate, show = function(v)
		return string.format("%.2f Hz", lfo_rate(v))
	end },
	lfo_depth = { param = "lfo_depth", default = 0, show = pct },
	attack = { param = "attack", default = 0.06, show = secs },
	decay = { param = "decay", default = 0.3, show = secs },
	sustain = { param = "sustain", default = 0.65, show = pct },
	release = { param = "release", default = 0.25, show = secs },
	vol = { param = "vol", default = 0.6, show = pct },
	glide = { default = 0.04, show = secs },
	vib_rate = { param = "vib_rate", default = 5.5, show = function(v)
		return string.format("%.1f Hz", v)
	end },
	vib_depth = { param = "vib_depth", default = 0, show = function(v)
		return string.format("%.2f st", v)
	end },
	drive = { param = "drive", default = 1, show = function(v)
		return string.format("× %.1f", v)
	end },
	bits = { param = "bits", default = 16, show = function(v)
		return `{math.round(v)} bit`
	end },
	rate = { param = "rate", default = 1, map = sample_rate, show = function(v)
		return hz(sample_rate(v))
	end },
	echo_time = { param = "echo_time", default = 0.33, show = secs },
	echo_fb = { param = "echo_fb", default = 0.35, show = pct },
	echo_mix = { param = "echo_mix", default = 0.25, show = pct },
	reverb = { default = 0.2, show = pct },
	tempo = { default = 118, show = function(v)
		return `{math.round(v)} bpm`
	end },
	pattern = { default = 1 },
}

-- What each preset sets (the rest goes back to its default).
local PRESETS: { [string]: { [string]: number } } = {
	Brass = {},
	Bass = { saw = 0.6, square = 0.5, pw = 0.3, sub = 0.8, detune = 6, cutoff = 0.42, res = 0.45, fenv = 0.55,
		shape = 1, echo_mix = 0, reverb = 0.05, drive = 2.5, glide = 0.02 },
	Lead = { saw = 1, sub = 0.2, detune = 18, cutoff = 0.68, res = 0.25, fenv = 0.3, shape = 2, vib_depth = 0.25,
		glide = 0.09, echo_mix = 0.3, echo_time = 0.36, drive = 1.8 },
	Pad = { saw = 0.7, tri = 0.6, sub = 0, detune = 35, cutoff = 0.5, res = 0.15, fenv = 0.2, lfo_depth = 0.25,
		lfo_rate = 0.25, shape = 4, echo_mix = 0.35, echo_fb = 0.5, reverb = 0.6 },
	Pluck = { saw = 0.2, square = 0.7, pw = 0.25, sub = 0, cutoff = 0.45, res = 0.5, fenv = 0.75, shape = 1,
		echo_mix = 0.4, echo_time = 0.25, echo_fb = 0.45, reverb = 0.3 },
	Chip = { saw = 0, square = 1, pw = 0.125, sub = 0, detune = 0, cutoff = 0.95, res = 0, fenv = 0, shape = 2,
		bits = 5, rate = 0.55, vib_depth = 0.15, vib_rate = 7, echo_mix = 0.15, reverb = 0.1 },
	Wobble = { saw = 0.8, square = 0.4, sub = 0.9, detune = 10, cutoff = 0.3, res = 0.7, fenv = 0, lfo_depth = 0.8,
		lfo_rate = 0.5, shape = 2, drive = 4, echo_mix = 0.1, reverb = 0.1 },
}

-- The amplitude envelope's shapes the presets start from (`shape`): attack, decay, sustain,
-- release.
local ENVELOPE = { "attack", "decay", "sustain", "release" }
local SHAPES = {
	{ 0.002, 0.4, 0, 0.15 }, -- pluck
	{ 0.006, 0.05, 0.9, 0.06 }, -- organ
	{ 0.06, 0.3, 0.65, 0.25 }, -- brass
	{ 0.7, 1.0, 0.75, 1.6 }, -- pad
}

-- Computer keys: an octave from C, its sharps on the row above.
local KEYS = { "a", "w", "s", "e", "d", "f", "t", "g", "y", "h", "u", "j", "k", "o", "l" }
local NAMES = { "C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B" }
-- The arpeggiator's chords when no key is held: Am, F, C, G (semitones above the first C).
local PROGRESSION = { { 9, 12, 16, 21 }, { 5, 9, 12, 17 }, { 0, 4, 7, 12 }, { 7, 11, 14, 19 } }

function SynthPanel:start()
	self.synth = self.synth or Scene.find("Synth")
	self._audio = (self.synth :: Entity).audio
	self._values = {}
	self._held = {} -- notes held, in order (the last sounds)
	self._octave = 3
	self._freq = 220
	self._target = 220
	self._arp = false
	self._drums = true
	self._step = 0
	self._step_time = 0
	self._arp_note = nil
	self._ui = self.entity
	self._keyboard = self._ui:find_descendant("Keyboard")
	self._lit = {}
	for key, c in CONTROLS do
		self:_set(key, c.default)
	end
	self:_redraw()
	self:_show_note(nil)
end

-- ---- Controls ----

-- A control's change (UiForward's): the row's key and its new value.
function SynthPanel:change(value: any, key: string)
	if type(value) == "number" and self._values[key] ~= value then
		self:_set(key, value)
		self:_redraw()
	end
end

function SynthPanel:_set(key: string, value: number)
	local c = CONTROLS[key]
	if c == nil then
		return
	end
	self._values[key] = value
	if c.param then
		self._audio:set(c.param, if c.map then c.map(value) else value)
	elseif key == "reverb" then
		Audio.set_bus_reverb("effects", value * 0.6, 0.75, 0.45, 0.2)
	end
	local row = self._ui:find_descendant(key)
	if row then
		local text = row:find("Value")
		if text and c.show then
			text:get_component("UiText").text = c.show(value)
		end
		local control = row:find("Control")
		if control then
			local slider = control:get_component("UiSlider")
			local dropdown = control:get_component("UiDropdown")
			if slider and slider.value ~= value then
				slider.value = value
			elseif dropdown and dropdown.value ~= value then
				dropdown.value = value
			end
		end
	end
end

function SynthPanel:preset(_value: any, name: string)
	local values = table.clone(PRESETS[name])
	-- Its envelope: one of the shapes (brass by default).
	local shape = SHAPES[values.shape or 3]
	for i, key in ENVELOPE do
		values[key] = shape[i]
	end
	for key, c in CONTROLS do
		if key ~= "tempo" and key ~= "pattern" then
			self:_set(key, if values[key] ~= nil then values[key] else c.default)
		end
	end
	self:_redraw()
	local label = self._ui:find_descendant("Preset Name")
	if label then
		label:get_component("UiText").text = name
	end
end

function SynthPanel:toggle(on: boolean, what: string)
	if what == "arp" then
		self._arp = on
		self._step, self._step_time = 0, 0
		if not on then
			self:_arp_release()
		end
	elseif what == "drums" then
		self._drums = on
	end
end

-- ---- Notes ----

local function freq(midi: number): number
	return 440 * 2 ^ ((midi - 69) / 12)
end

function SynthPanel:_midi(note: number): number
	return 12 * (self._octave + 1) + note
end

function SynthPanel:key_down(note: number)
	local i = table.find(self._held, note)
	if i then
		table.remove(self._held, i)
	end
	table.insert(self._held, note)
	if not self._arp then
		self:_play(note)
	end
	self:_light(note, true)
end

function SynthPanel:key_up(note: number)
	local i = table.find(self._held, note)
	if i == nil then
		return
	end
	table.remove(self._held, i)
	self:_light(note, false)
	if self._arp then
		return
	end
	local last = self._held[#self._held]
	if last then
		self:_glide_to(last) -- back to the note still held, without a new attack
	else
		self._audio:set("gate", 0)
		self:_show_note(nil)
	end
end

function SynthPanel:_glide_to(note: number)
	self._target = freq(self:_midi(note))
	self:_show_note(note)
end

function SynthPanel:_play(note: number)
	self:_glide_to(note)
	if (self._values.glide or 0) <= 0.001 then
		self._freq = self._target
		self._audio:set("freq", self._freq)
	end
	self._audio:set("gate", 1)
	self._audio:trigger("note")
end

function SynthPanel:_show_note(note: number?)
	local label = self._ui:find_descendant("Now Playing")
	if label == nil then
		return
	end
	local text
	if note then
		local midi = self:_midi(note)
		text = `<size=44><b>{NAMES[midi % 12 + 1]}{midi // 12 - 1}</b></size>\n<size=20>{hz(freq(midi))}</size>`
	else
		text = `<size=44><b>C{self._octave}</b></size>\n<size=20>Z and X change the octave</size>`
	end
	label:get_component("UiText").text = text
end

-- A key lit while it sounds (held, or played by the arpeggiator).
function SynthPanel:_light(note: number, on: boolean)
	local key = self._keyboard and self._keyboard:find(`Key {note}`)
	if key == nil then
		return
	end
	local img = key:get_component("UiImage")
	local black = table.find({ 1, 3, 6, 8, 10 }, note % 12) ~= nil
	if on then
		img.color = self.accent
	else
		img.color = if black then vector.create(0.1, 0.1, 0.13) else vector.create(0.92, 0.93, 0.95)
	end
end

-- ---- Every frame: the computer keyboard, glide, the arpeggiator ----

function SynthPanel:update(dt: number)
	for i, k in KEYS do
		if Input.key_pressed(k) then
			self:key_down(i - 1)
		elseif Input.key_released(k) then
			self:key_up(i - 1)
		end
	end
	for _, change in ({ { "z", -1 }, { "x", 1 } } :: { { any } }) do
		if Input.key_pressed(change[1]) then
			self._octave = math.clamp(self._octave + change[2], 1, 6)
			self:_show_note(nil)
		end
	end
	-- Glide: the pitch slides to the note over the glide's time (in octaves, evenly).
	local glide = self._values.glide or 0
	if glide > 0.001 then
		local k = 1 - math.exp(-dt / (glide * 0.4))
		self._freq = self._freq * (self._target / self._freq) ^ k
	else
		self._freq = self._target
	end
	self._audio:set("freq", self._freq)
	if self._arp then
		self:_arp_update(dt)
	end
	self:_animate_wave(dt)
end

function SynthPanel:_arp_notes(): { number }
	if #self._held > 0 then
		local notes = table.clone(self._held)
		table.sort(notes)
		return notes
	end
	local bar = (self._step // 16) % #PROGRESSION
	return PROGRESSION[bar + 1]
end

function SynthPanel:_arp_release()
	if self._arp_note then
		self:_light(self._arp_note, false)
		self._arp_note = nil
	end
	self._audio:set("gate", 0)
end

function SynthPanel:_arp_update(dt: number)
	local step_len = 60 / (self._values.tempo or 120) / 4 -- sixteenths
	self._step_time += dt
	if self._arp_note and self._step_time > step_len * 0.55 then
		self:_arp_release()
	end
	if self._step_time < step_len then
		return
	end
	self._step_time -= step_len
	self._step += 1
	local notes = self:_arp_notes()
	local n = #notes
	local pattern = self._values.pattern or 1
	local i
	if pattern == 1 then
		i = self._step % n + 1
	elseif pattern == 2 then
		i = n - self._step % n
	elseif pattern == 3 then
		local cycle = math.max(1, 2 * n - 2)
		local p = self._step % cycle
		i = if p < n then p + 1 else cycle - p + 1
	else
		i = math.random(1, n)
	end
	local note = notes[i]
	self._arp_note = note
	self:_light(note, true)
	self:_play(note)
	-- The drums: a kick on the beat, hi-hats between, an open one on the off-beat.
	if self._drums then
		local s = self._step % 4
		if s == 1 then
			Audio.play_clip(self.kick, 0.9, 1, { punch = if self._step % 16 == 1 then 1 else 0.5 })
		elseif s == 3 then
			Audio.play_clip(self.hat, 0.7, 1, { open = 1 })
		else
			Audio.play_clip(self.hat, 0.5, 1, { open = 0 })
		end
	end
end

-- ---- The displays: what the oscillators make, the filter's response, the envelope ----

function SynthPanel:_line(name: string): any
	local e = self._ui:find_descendant(name)
	return e and e:get_component("UI Line")
end

-- One and a half cycles of the oscillators' mix, as they're set (the noise jitters it).
function SynthPanel:_wave_points(phase: number): { vector }
	local v = self._values
	local pts = {}
	local samples = {}
	local peak = 0.001
	local count = 160
	for i = 0, count do
		local t = i / count * 1.5 + phase
		local f = t % 1
		local saw = 2 * f - 1
		local sq = if f < (v.pw or 0.5) then 1 else -1
		local tri = 1 - 4 * math.abs(f - 0.5)
		local sub = if (t * 0.5) % 1 < 0.5 then 1 else -1
		local s = math.sin(f * 2 * math.pi) * v.sine + saw * v.saw + sq * v.square * 0.7 + tri * v.tri
			+ sub * v.sub * 0.6 + (math.random() * 2 - 1) * v.noise * 0.4
		samples[i + 1] = s
		peak = math.max(peak, math.abs(s))
	end
	for i, s in samples do
		pts[i] = vector.create((i - 1) / count, 0.5 - 0.42 * s / peak, 0)
	end
	return pts
end

function SynthPanel:_animate_wave(_dt: number)
	local line = self:_line("Wave")
	if line and self._values.noise > 0 then
		line.points = self:_wave_points(0)
	end
end

-- The filter's response (the synth's state variable filter), in decibels over 20 Hz–20 kHz.
function SynthPanel:_filter_points(): { vector }
	local v = self._values
	local fc = cutoff(v.cutoff)
	local k = 1.414 * (1 - v.res * 0.99)
	local mode = v.fmode
	local pts = {}
	local count = 120
	for i = 0, count do
		local f = 20 * 1000 ^ (i / count)
		local x = f / fc
		local re, im = 1 - x * x, k * x
		local d = math.sqrt(re * re + im * im)
		local mag
		if mode == 1 then
			mag = 1 / d
		elseif mode == 2 then
			mag = x * x / d
		elseif mode == 3 then
			mag = 1.6 * x / d
		else
			mag = math.abs(re) / d
		end
		local db = math.clamp(20 * math.log10(math.max(mag, 1e-4)), -48, 24)
		pts[i + 1] = vector.create(i / count, db, 0)
	end
	return pts
end

function SynthPanel:_envelope_points(): { vector }
	local v = self._values
	local a, d, sus, r = v.attack or 0, v.decay or 0, v.sustain or 0, v.release or 0
	local hold = 0.5
	local t1, t2 = a, a + d
	local t3 = t2 + hold
	return {
		vector.create(0, 0, 0),
		vector.create(t1, 1, 0),
		vector.create(t2, sus, 0),
		vector.create(t3, sus, 0),
		vector.create(t3 + r, 0, 0),
	}
end

function SynthPanel:_redraw()
	local wave = self:_line("Wave")
	if wave then
		wave.points = self:_wave_points(0)
	end
	local filter = self:_line("Response")
	if filter then
		filter.points = self:_filter_points()
	end
	local env = self:_line("Envelope")
	if env then
		local pts = self:_envelope_points()
		env.points = pts
		env.data_max = vector.create(math.max(pts[5].x, 1), 1.05, 0)
	end
end

return SynthPanel
