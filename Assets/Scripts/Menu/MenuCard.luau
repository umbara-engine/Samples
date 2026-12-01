--!strict
-- A start screen card: it lights up in its colour while the pointer is over it.
local MenuCard = GameScript()

MenuCard.accent = Color(0.4, 0.7, 1)

function MenuCard:start()
	self._fx = self.entity:get_component("UiEffects")
	self._glow = 0
	self._target = 0
end

function MenuCard:on_pointer_enter(_p: PointerEvent)
	self._target = 1
end

function MenuCard:on_pointer_exit(_p: PointerEvent)
	self._target = 0
end

function MenuCard:update(_dt: number)
	local fx = self._fx
	if fx == nil then
		return
	end
	self._glow += (self._target - self._glow) * (1 - math.exp(-12 * Time.unscaled_dt))
	fx.glow = self._glow > 0.01
	fx.glow_color = self.accent
	fx.glow_alpha = 0.55 * self._glow
	fx.outline_color = self.accent
	fx.outline_alpha = 0.15 + 0.6 * self._glow
end

return MenuCard
