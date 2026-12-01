--!strict
-- Makes its renderer's glow breathe: the material's emission_intensity, set for this
-- renderer alone (the material asset, shared with others, stays as it is).
local Pulse = GameScript()

Pulse.low = Field(1, { tooltip = "Emission intensity at its dimmest" })
Pulse.high = Field(12, { tooltip = "At its brightest" })
Pulse.speed = Field(0.5, { tooltip = "Breaths a second" })
Pulse.phase = Field(0, { tooltip = "Where in its breath it starts (0 to 1)" })
Pulse.scale = Field(1, { tooltip = "Multiplies both, for a script that dims every glow at once" })

function Pulse:update(_dt: number)
	local t = 0.5 + 0.5 * math.sin((Time.time * self.speed + self.phase) * math.pi * 2)
	self.renderer:set_float("emission_intensity", (self.low + (self.high - self.low) * t * t) * self.scale)
end

return Pulse
