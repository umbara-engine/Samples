--!strict
-- Drives its entity along a spline: so many meters a second, in its own lane (meters to the
-- side of the curve), leaning with the road's banking. Its Trail Renderer leaves the light
-- trail behind it.
local SplineFollower = GameScript()

SplineFollower.track = Field("Track", { tooltip = "The name of the entity with the Spline" })
SplineFollower.speed = Field(20, { tooltip = "Meters a second" })
SplineFollower.start_at = Field(0, { tooltip = "Meters along the spline it starts at" })
SplineFollower.lane = Field(0, { tooltip = "Meters to the right of the curve" })
SplineFollower.height = 0.35

SplineFollower.speed_scale = 1 -- set by the scene's panel

function SplineFollower:start()
	self._track = Scene.find(self.track)
	self.distance = self.start_at
	self:_place()
end

function SplineFollower:_place()
	if self._track == nil then
		return
	end
	local spline = self._track.spline
	local place = spline:at(self.distance)
	local p = place.position + place.right * self.lane + place.up * self.height
	self.transform.position = p
	-- Facing along the curve, its top along the road's up (banked turns lean it).
	self.transform.quaternion = Quat.look_rotation(place.forward, place.up)
end

function SplineFollower:update(dt: number)
	if self._track == nil then
		return
	end
	local length = self._track.spline.length
	self.distance = (self.distance + self.speed * self.speed_scale * dt) % length
	self:_place()
end

return SplineFollower
