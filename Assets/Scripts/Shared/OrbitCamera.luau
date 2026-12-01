--!strict
-- A camera that circles a point: drag with the left or right mouse button (outside the
-- interface; only the right one when left_drag is off) to look around, the wheel to come
-- closer. Left alone for a while, it turns slowly by itself. Other scripts move it with
-- fly_to().
local OrbitCamera = GameScript()

OrbitCamera.target = Field(vector.create(0, 1, 0), { tooltip = "The point it looks at" })
OrbitCamera.distance = Range(10, 1, 80)
OrbitCamera.yaw = Field(30, { tooltip = "Degrees round the target (0: looking along -Z)" })
OrbitCamera.pitch = Range(20, -20, 85)
OrbitCamera.auto_spin = Field(4, { tooltip = "Degrees a second it turns while left alone" })
OrbitCamera.min_distance = 2
OrbitCamera.max_distance = 40
OrbitCamera.sensitivity = 0.25
OrbitCamera.left_drag = Field(true, { tooltip = "Off: only the right button drags (the left one is the game's)" })
OrbitCamera.smoothing = Field(5, { tooltip = "How quickly it follows: higher is snappier" })

function OrbitCamera:start()
	-- Where it is now; the fields are where it's going.
	self._target = self.target
	self._distance = self.distance
	self._yaw = self.yaw
	self._pitch = self.pitch
	self._idle = 99
	self._dragging = false
	self:_place()
end

-- Glides to look at `target` from `distance` meters, `yaw` and `pitch` degrees round it.
function OrbitCamera:fly_to(target: vector, distance: number?, yaw: number?, pitch: number?)
	self.target = target
	self.distance = distance or self.distance
	self.yaw = yaw or self.yaw
	self.pitch = pitch or self.pitch
	self._idle = 0
end

function OrbitCamera:_place()
	local yaw = math.rad(self._yaw)
	local pitch = math.rad(self._pitch)
	local offset = vector.create(math.sin(yaw) * math.cos(pitch), math.sin(pitch), math.cos(yaw) * math.cos(pitch))
	self.transform.position = self._target + offset * self._distance
	self.transform:look_at(self._target)
end

function OrbitCamera:post_update(dt: number)
	local real_dt = Time.unscaled_dt
	-- A drag starts outside the interface and lasts while a button is held.
	local left = self.left_drag
	if ((left and Input.key_pressed("mouse0")) or Input.key_pressed("mouse1")) and not UI.pointer_over_ui then
		self._dragging = true
	end
	if not ((left and Input.mouse_button(0)) or Input.mouse_button(1)) then
		self._dragging = false
	end
	if self._dragging then
		local dx, dy = Input.mouse_delta()
		self.yaw -= dx * self.sensitivity
		self.pitch = math.clamp(self.pitch + dy * self.sensitivity, -20, 85)
		self._idle = 0
	end
	local wheel = Input.mouse_wheel()
	if wheel ~= 0 and not UI.pointer_over_ui then
		self.distance = math.clamp(self.distance * (1 - wheel * 0.1), self.min_distance, self.max_distance)
		self._idle = 0
	end
	self._idle += real_dt
	if self._idle > 4 then
		self.yaw += self.auto_spin * real_dt
	end
	local k = 1 - math.exp(-self.smoothing * real_dt)
	self._target = self._target + (self.target - self._target) * k
	self._distance += (self.distance - self._distance) * k
	self._yaw += (self.yaw - self._yaw) * k
	self._pitch += (self.pitch - self._pitch) * k
	self:_place()
end

return OrbitCamera
