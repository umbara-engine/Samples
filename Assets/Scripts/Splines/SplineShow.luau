--!strict
-- The splines sample's panel: the camera (an orbit over the circuit, chasing a car, riding
-- a rail of its own along a second spline, or on board), the cars' speed, their trails, and
-- more cars (copies of the first, spread along the track).
local SplineShow = GameScript()

local COLORS = {
	vector.create(0.3, 0.88, 0.9),
	vector.create(1.0, 0.4, 0.7),
	vector.create(1.0, 0.75, 0.3),
	vector.create(0.55, 0.5, 1.0),
	vector.create(0.45, 0.95, 0.5),
}

function SplineShow:start()
	self._camera = Camera.main()
	self._orbit = self._camera and self._camera:get_component("OrbitCamera")
	self._mode = 1
	self._rail_distance = 0
	self._speed = 1
	self._info = self.entity:find_descendant("Info")
	self._track = Scene.find("Track")
	self._rail = Scene.find("Camera Rail")
end

function SplineShow:_followers(): { any }
	return Scene.find_objects("SplineFollower")
end

function SplineShow:change(value: any, key: string)
	if key == "camera" then
		self._mode = value
		if self._orbit then
			self._orbit.enabled = value == 1
		end
	elseif key == "speed" then
		self._speed = value
		for _, f in self:_followers() do
			f.speed_scale = value
		end
	elseif key == "trails" then
		for _, f in self:_followers() do
			local trail = f.entity:get_component_in_children("Trail Renderer")
			if trail then
				trail.emitting = value
			end
		end
	end
	local row = self.entity:find_descendant(key)
	local shown = row and row:find("Value")
	if shown and type(value) == "number" and key == "speed" then
		shown:get_component("UiText").text = string.format("× %.2f", value)
	end
end

function SplineShow:add_car()
	local cars = self:_followers()
	local first = cars[1]
	if first == nil or #cars >= 24 then
		return
	end
	local copy = first.entity:clone()
	if copy == nil then
		return
	end
	local f = copy:get_component("SplineFollower")
	local length = self._track.spline.length
	f.start_at = (first.distance + length * math.random()) % length
	f.distance = f.start_at
	f.speed = 14 + math.random() * 16
	f.lane = (math.random(0, 2) - 1) * 2.6
	f.speed_scale = self._speed
	local c = COLORS[#cars % #COLORS + 1]
	local body = copy:find("Body")
	if body then
		body:get_component("Mesh Renderer").color = c
	end
	local trail = copy:get_component_in_children("Trail Renderer")
	if trail then
		trail:clear()
	end
end

function SplineShow:post_update(dt: number)
	local cam = self._camera
	local cars = self:_followers()
	local lead = cars[1]
	if self._info then
		local length = if self._track then self._track.spline.length else 0
		self._info:get_component("UiText").text = string.format(
			"Track: <b>%.0f m</b> long  ·  %d cars  ·  lead car at %.0f km/h",
			length, #cars, if lead then lead.speed * lead.speed_scale * 3.6 else 0
		)
	end
	if cam == nil or lead == nil or self._mode == 1 then
		return
	end
	local spline = self._track.spline
	local t = cam.transform
	if self._mode == 2 then
		-- Chasing: behind the lead car along the curve, above it, looking ahead of it.
		local behind = spline:at((lead.distance - 9) % spline.length)
		local ahead = spline:at((lead.distance + 6) % spline.length)
		local want = behind.position + behind.right * lead.lane + behind.up * 3.2
		t.position = t.position + (want - t.position) * (1 - math.exp(-dt * 8))
		t:look_at(ahead.position + ahead.up * 0.8)
	elseif self._mode == 3 and self._rail then
		-- On a rail: the camera's own spline, high over the circuit, looking at the lead car.
		local rail = self._rail.spline
		self._rail_distance = (self._rail_distance + 9 * dt) % rail.length
		t.position = rail:at(self._rail_distance).position
		t:look_at(lead.transform.world_position)
	elseif self._mode == 4 then
		-- On board: just above the car, looking down the road.
		local here = spline:at(lead.distance)
		local ahead = spline:at((lead.distance + 12) % spline.length)
		t.position = lead.transform.world_position + here.up * 1.1
		t:look_at(ahead.position + ahead.right * lead.lane + ahead.up * 0.8)
	end
end

return SplineShow
