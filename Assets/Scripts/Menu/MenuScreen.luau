--!strict
-- The start screen: its interface fades in, and the last card quits.
local MenuScreen = GameScript()

MenuScreen.fade_time = 0.8

function MenuScreen:start()
	self._group = self.entity:get_component("UiGroup")
	self._t = 0
	-- Samples leave things as they found them, but a menu that opens after one changed the
	-- time scale shouldn't stay slow.
	Time.time_scale = 1
end

function MenuScreen:update(_dt: number)
	self._t += Time.unscaled_dt
	if self._group then
		local a = math.clamp(self._t / self.fade_time, 0, 1)
		self._group.alpha = a * a * (3 - 2 * a)
	end
end

function MenuScreen:quit()
	App.quit()
end

return MenuScreen
