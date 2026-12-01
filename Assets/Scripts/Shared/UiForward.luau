--!strict
-- Hands a UI control's events to a function of the scene's controller script, so one script
-- owns a whole menu: a button's click, a slider's value, a toggle's state, a dropdown's choice.
--
-- `handler` names the controller script (found with Scene.find_object), `method` its
-- function, called as handler:method(value, arg, control): `value` is the event's (nil for a
-- click), `arg` this control's word for it, `control` this entity.
local UiForward = GameScript()

UiForward.handler = Field("", { tooltip = "The controller script's name" })
UiForward.method = Field("", { tooltip = "Its function: function(self, value, arg, control)" })
UiForward.arg = Field("", { tooltip = "Passed to it as the second argument" })

function UiForward:_forward(value: any)
	local target = Scene.find_object(self.handler)
	if target == nil then
		Log.warn(`{self.entity.name}: there is no {self.handler} script in the scene`)
		return
	end
	local f = target[self.method]
	if type(f) ~= "function" then
		Log.warn(`{self.entity.name}: {self.handler} has no function {self.method}`)
		return
	end
	f(target, value, self.arg, self.entity)
end

function UiForward:on_click()
	self:_forward(nil)
end

function UiForward:on_value_changed(value: any)
	self:_forward(value)
end

return UiForward
