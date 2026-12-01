--!strict
-- The physics sample: click to throw a ball where the pointer is, and the panel's buttons
-- rain balls, blow the tower up, swing the wrecking ball, tip the dominoes, slow time down
-- and change gravity. Everything else is the physics engine's: bodies, colliders, a bouncy
-- physics material, joints (the chain is tied together by ChainBuilder at start).
local PhysicsLab = GameScript()

PhysicsLab.ball = Prefab()
PhysicsLab.throw_speed = Range(22, 5, 50)
PhysicsLab.explosion_force = Field(18, { tooltip = "Impulse at the centre, falling off with distance" })
PhysicsLab.explosion_radius = 7
PhysicsLab.max_balls = Field(160, { tooltip = "The oldest go when there are more" })

local COLORS = {
	vector.create(0.95, 0.3, 0.25),
	vector.create(1.0, 0.75, 0.2),
	vector.create(0.35, 0.85, 0.45),
	vector.create(0.3, 0.6, 1.0),
	vector.create(0.75, 0.45, 1.0),
}

function PhysicsLab:start()
	self._balls = {}
	self._camera = Camera.main()
	self._stats = self.entity:find_descendant("Stats")
	self._stat_time = 0
	Time.time_scale = 1
	Physics.gravity = vector.create(0, -9.81, 0)
	-- Show the sliders' values as the scene starts them.
	for _, key in { "gravity", "speed" } do
		local row = self.entity:find_descendant(key)
		local slider = row and row:find("Control")
		if slider then
			self:change(slider:get_component("UiSlider").value, key)
		end
	end
end

function PhysicsLab:_spawn_ball(at: vector, velocity: vector): Entity?
	local ball = Scene.instantiate(self.ball, at)
	if ball == nil then
		return nil
	end
	ball:get_component("MeshRenderer").color = COLORS[math.random(1, #COLORS)]
	ball.rigidbody.velocity = velocity
	table.insert(self._balls, ball)
	while #self._balls > self.max_balls do
		local old = table.remove(self._balls, 1)
		if old and old.exists then
			old:destroy()
		end
	end
	return ball
end

function PhysicsLab:update(_dt: number)
	-- A click outside the interface throws a ball from the camera towards the pointer.
	if Input.key_pressed("mouse0") and not UI.pointer_over_ui and self._camera then
		local x, y = Input.mouse_position()
		local origin, dir = Camera.screen_to_ray(x, y)
		self:_spawn_ball(origin + dir * 1.5, dir * self.throw_speed)
	end
	-- What the bodies are doing, twice a second.
	self._stat_time += Time.unscaled_dt
	if self._stat_time > 0.5 and self._stats then
		self._stat_time = 0
		local bodies = Scene.find_with_component("Rigid Body")
		local sleeping = 0
		for _, e in bodies do
			if e.rigidbody.is_sleeping then
				sleeping += 1
			end
		end
		self._stats:get_component("UiText").text =
			`<b>{#bodies}</b> rigid bodies  ·  {sleeping} asleep  ·  time × {string.format("%.2f", Time.time_scale)}`
	end
end

-- ---- The panel's buttons and controls ----

function PhysicsLab:rain()
	self:start_coroutine(function()
		for _ = 1, 40 do
			local at = vector.create(math.random() * 8 - 4, 14 + math.random() * 4, math.random() * 8 - 4)
			self:_spawn_ball(at, vector.create(0, 0, 0))
			wait(0.03)
		end
	end)
end

function PhysicsLab:explode()
	local tower = Scene.find("Tower")
	local here = if tower then tower.transform.world_position + vector.create(0, 0.5, 0) else vector.create(0, 0, 0)
	for _, e in Physics.overlap_sphere(here, self.explosion_radius) do
		local body = e.rigidbody
		if body.exists then
			local away = e.transform.world_position - here
			local d = math.max(vector.magnitude(away), 0.5)
			local push = vector.normalize(away + vector.create(0, 0.8, 0)) * self.explosion_force * (1 - d / (self.explosion_radius + 1))
			body:wake_up()
			body:add_force(push, "velocity_change")
			body.angular_velocity = vector.create(math.random() - 0.5, math.random() - 0.5, math.random() - 0.5) * 8
		end
	end
	local flash = Scene.find("Blast")
	if flash and flash.particles then
		flash.transform.position = here
		flash.particles:emit(60)
	end
end

function PhysicsLab:swing()
	local ball = Scene.find("Wrecking Ball")
	if ball then
		ball.rigidbody:wake_up()
		ball.rigidbody:add_force(vector.create(8.5, 0, 0), "velocity_change") -- towards the crates
	end
end

function PhysicsLab:dominoes()
	local first = Scene.find("Domino 1")
	if first then
		first.rigidbody:wake_up()
		first.rigidbody:add_force_at(first.transform.right * 1.5, first.transform.world_position + vector.create(0, 0.45, 0), "velocity_change")
	end
end

function PhysicsLab:reset()
	Scene.load("Physics")
end

function PhysicsLab:change(value: any, key: string)
	if key == "slow" then
		Time.time_scale = if value then 0.25 else 1
	elseif key == "gravity" then
		Physics.gravity = vector.create(0, -value, 0)
		-- Bodies asleep don't notice gravity changing until something wakes them.
		for _, e in Scene.find_with_component("Rigid Body") do
			e.rigidbody:wake_up()
		end
	elseif key == "speed" then
		self.throw_speed = value
	end
	local row = self.entity:find_descendant(key)
	local shown = row and row:find("Value")
	if shown and type(value) == "number" then
		shown:get_component("UiText").text = if key == "gravity"
			then string.format("%.1f m/s²", value)
			else `{math.round(value)} m/s`
	end
end

return PhysicsLab
