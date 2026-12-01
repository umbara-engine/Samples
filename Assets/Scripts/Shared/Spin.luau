--!strict
-- Turns its entity steadily, and bobs it up and down if asked.
local Spin = GameScript()

Spin.speed = Field(vector.create(0, 30, 0), { tooltip = "Degrees a second about each axis" })
Spin.bob_height = Field(0, { tooltip = "Meters up and down (0: none)" })
Spin.bob_speed = Field(1, { tooltip = "Bobs a second" })

function Spin:start()
	self._base = self.transform.position
	self._phase = math.random() * math.pi * 2
end

function Spin:update(dt: number)
	self.transform:rotate(self.speed * dt)
	if self.bob_height ~= 0 then
		local y = math.sin(Time.time * self.bob_speed * math.pi * 2 + self._phase) * self.bob_height
		self.transform.position = self._base + vector.create(0, y, 0)
	end
end

return Spin
