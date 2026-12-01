--!strict
-- A key of the on-screen keyboard: pressed with the pointer, it plays its note until it's
-- let go (or the pointer slides off it).
local SynthKey = GameScript()

SynthKey.note = Field(0, { tooltip = "Semitones above the keyboard's first C" })

function SynthKey:on_pointer_down(_p: PointerEvent)
	self._down = true
	Scene.find_object("SynthPanel"):key_down(self.note)
end

function SynthKey:on_pointer_up(_p: PointerEvent)
	self:_release()
end

function SynthKey:on_pointer_exit(_p: PointerEvent)
	self:_release()
end

function SynthKey:_release()
	if self._down then
		self._down = false
		Scene.find_object("SynthPanel"):key_up(self.note)
	end
end

return SynthKey
