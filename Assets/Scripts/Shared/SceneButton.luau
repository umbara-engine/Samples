--!strict
-- Opens a scene when its button is clicked, or when its key is pressed: every sample's
-- "Menu" button (and Escape) goes back to the start screen this way.
local SceneButton = GameScript()

SceneButton.scene = Field("Menu", { tooltip = "The scene to open, by its file's name" })
SceneButton.hotkey = Field("", { tooltip = "A key that does the same (\"escape\"), or nothing" })

function SceneButton:on_click()
	Scene.load(self.scene)
end

function SceneButton:update(_dt: number)
	if self.hotkey ~= "" and Input.key_pressed(self.hotkey) then
		Scene.load(self.scene)
	end
end

return SceneButton
