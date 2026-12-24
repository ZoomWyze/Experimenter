"""Original apparatus moved out of central Studio routing into its task plugin."""
import math
import numpy as np
def quat_y(angle: float) -> np.ndarray:
    return np.array([math.cos(angle / 2), 0.0, math.sin(angle / 2), 0.0])

def quat_x(angle: float) -> np.ndarray:
    return np.array([math.cos(angle / 2), math.sin(angle / 2), 0.0, 0.0])

class Collision1DIsaacScene:
    task_id="collision_1d"
    def __init__(self,context):
        self.context=context
        self.root_path=context.root(self.task_id)
        self.overview_camera=([3.45,-4.45,2.85],[0,0,.69])
        from pxr import UsdGeom
        stage=context.stage
        root,box,sphere,cylinder=context.root,context.box,context.sphere,context.cylinder

        # The old runtime hid the shared table for this task. AI4S-Experimenter forbids that
        # central special case: place the unchanged apparatus 0.47 m higher instead.
        class Placed:
            def __init__(self,obj): self.obj=obj
            def set_world_pose(self,position,orientation=None):
                return self.obj.set_world_pose(np.asarray(position)+np.array([0,0,.47]),orientation)
            def set_local_scale(self,scale): return self.obj.set_local_scale(scale)
        def place(factory):
            def build(path,position,*args,**kwargs):
                return Placed(factory(path,np.asarray(position)+np.array([0,0,.47]),*args,**kwargs))
            return build
        box,sphere,cylinder=place(box),place(sphere),place(cylinder)
        SEVEN_SEGMENTS = {
            "0": "abcdef",
            "1": "bc",
            "2": "abged",
            "3": "abgcd",
            "4": "fgbc",
            "5": "afgcd",
            "6": "afgecd",
            "7": "abc",
            "8": "abcdefg",
            "9": "abfgcd",
        }
        def seven_segment_number(path: str, value: int, position, height: float = .030) -> None:
            """Build a small, camera-readable two-digit ruler label from cuboids."""
            text = str(int(value))
            digit_width = height * .56
            spacing = height * .72
            start_x = float(position[0]) - spacing * (len(text) - 1) / 2
            y, center_z = float(position[1]), float(position[2])
            horizontal = (digit_width, .018, height * .11)
            vertical = (height * .11, .018, height * .43)
            offsets = {
                "a": (0.0, height * .50, horizontal),
                "b": (digit_width * .50, height * .25, vertical),
                "c": (digit_width * .50, -height * .25, vertical),
                "d": (0.0, -height * .50, horizontal),
                "e": (-digit_width * .50, -height * .25, vertical),
                "f": (-digit_width * .50, height * .25, vertical),
                "g": (0.0, 0.0, horizontal),
            }
            for digit_index, digit in enumerate(text):
                center_x = start_x + digit_index * spacing
                for segment in SEVEN_SEGMENTS[digit]:
                    dx, dz, scale = offsets[segment]
                    box(
                        f"{path}/Digit{digit_index}/{segment}",
                        (center_x + dx, y, center_z + dz),
                        scale,
                        "black",
                        roughness=.78,
                    )
        cp = root("collision_1d")
        collision_rail_length = 4.0
        # Geometry must never be used as a scaled parent in USD.  Keep the container
        # transform neutral, otherwise child dimensions are multiplied by the slab's
        # four-metre scale (the previous Inlay appeared roughly 16 metres long).
        UsdGeom.Xform.Define(stage, f"{cp}/Tabletop")
        box(f"{cp}/Tabletop/SupportDeck", (0, 0, .009), (collision_rail_length, .52, .018), "black", metallic=.18, roughness=.34)
        box(f"{cp}/GuideRail/BottomTrack", (0, 0, .080), (collision_rail_length, .36, .055), "steel", metallic=.94, roughness=.17)
        box(f"{cp}/GuideRail/Center", (0, 0, .080), (collision_rail_length, .08, .055), "steel", metallic=.95, roughness=.20)
        for rail_y in (-.105, .105):
            rail_name = "SideNeg" if rail_y < 0 else "SidePos"
            box(
                f"{cp}/GuideRail/{rail_name}",
                (0, rail_y, .105),
                (collision_rail_length, .045, .055),
                "steel",
                metallic=.92,
                roughness=.16,
            )
        gate_x_positions = (-1.15, -.55, .55, 1.15)
        for sleeper_index, sleeper_x in enumerate(np.linspace(-collision_rail_length / 2 + .05, collision_rail_length / 2 - .05, 17)):
            if min(abs(float(sleeper_x) - gate_x) for gate_x in gate_x_positions) < .18:
                continue
            # The inlay top is z=.017 m. Sleepers start exactly there and overlap the
            # underside of the bearing track so no support can appear suspended.
            box(f"{cp}/GuideRail/Sleeper{sleeper_index}", (float(sleeper_x), 0, .047), (.10, .34, .060), "black", metallic=.48, roughness=.28)

        collision_gate_stations = dict(zip(("A_Pre", "A_Post", "B_Post", "B_Pre"), gate_x_positions))
        collision_beam_spacing = .10
        for gate_name, gate_x in collision_gate_stations.items():
            for beam_index in range(2):
                beam_x = gate_x + (beam_index - .5) * collision_beam_spacing
                for side, y in (("L", -.22), ("R", .22)):
                    box(
                        f"{cp}/Photogates/{gate_name}/Beam{beam_index}/Post{side}",
                        (beam_x, y, .235), (.035, .035, .39), "steel", metallic=.82, roughness=.18,
                    )
                    box(
                        f"{cp}/Photogates/{gate_name}/Beam{beam_index}/Mount{side}",
                        (beam_x, y, .047), (.055, .055, .060), "yellow", metallic=.38, roughness=.24,
                    )
                box(
                    f"{cp}/Photogates/{gate_name}/Beam{beam_index}/TopBar",
                    (beam_x, 0, .43), (.035, .475, .035), "steel", metallic=.82, roughness=.18,
                )
                box(
                    f"{cp}/Photogates/{gate_name}/Beam{beam_index}/BeamLine",
                    (beam_x, 0, .22), (.002, .405, .002), "red", roughness=.30, emissive=1.,
                )
                sphere(f"{cp}/Photogates/{gate_name}/Beam{beam_index}/Beacon", (beam_x, 0, .475), .028, "cyan", metallic=.15, roughness=.16)
            # Low mounting foot stays beneath the rail and outside the cart envelope.
            box(f"{cp}/Photogates/{gate_name}/Base", (gate_x, 0, .035), (.25, .50, .034), "yellow", metallic=.38, roughness=.24)
        UsdGeom.Xform.Define(stage, f"{cp}/ContactMarker")
        box(f"{cp}/ContactMarker/Post", (0, -.20, .075), (.05, .02, .114), "red", roughness=.30)
        sphere(f"{cp}/ContactMarker/Glow", (0, -.20, .14), .012, "red", metallic=.05, roughness=.18)

        # Start beyond the outer photogates, close to the two ends of the four-metre
        # track while retaining enough clearance for the cart body and bumper.
        collision_cart_start = {"A": -1.70, "B": 1.70}
        collision_mass_specs = {200: (.018, .023), 350: (.022, .027), 500: (.025, .030)}
        # The wheels sit on the two outer bearing rails.  Keeping their centers on the
        # rail centerlines also makes them visible from the presentation camera.
        collision_wheel_radius = .050
        collision_wheel_z = .1825
        collision_wheel_y = (-.105, .105)
        # Neutral cart containers prevent wheels, decks, and payloads from inheriting
        # the body's scale and translation.
        UsdGeom.Xform.Define(stage, f"{cp}/A_Cart")
        UsdGeom.Xform.Define(stage, f"{cp}/B_Cart")
        collision_a = box(f"{cp}/A_Cart/Body", (collision_cart_start["A"], 0, .22), (.24, .18, .18), "blue", metallic=.38, roughness=.20)
        collision_b = box(f"{cp}/B_Cart/Body", (collision_cart_start["B"], 0, .22), (.24, .18, .18), "amber", metallic=.38, roughness=.20)
        collision_cart_decks = {
            "A": box(f"{cp}/A_Cart/Deck", (collision_cart_start["A"], 0, .325), (.19, .20, .035), "white", metallic=.58, roughness=.17),
            "B": box(f"{cp}/B_Cart/Deck", (collision_cart_start["B"], 0, .325), (.19, .20, .035), "white", metallic=.58, roughness=.17),
        }
        collision_underframes = {
            "A": box(f"{cp}/A_Cart/Underframe", (collision_cart_start["A"], 0, .145), (.21, .16, .055), "steel", metallic=.84, roughness=.18),
            "B": box(f"{cp}/B_Cart/Underframe", (collision_cart_start["B"], 0, .145), (.21, .16, .055), "steel", metallic=.84, roughness=.18),
        }
        collision_accents = {
            "A": box(f"{cp}/A_Cart/Accent", (collision_cart_start["A"], -.101, .245), (.16, .012, .065), "cyan", metallic=.22, roughness=.18),
            "B": box(f"{cp}/B_Cart/Accent", (collision_cart_start["B"], -.101, .245), (.16, .012, .065), "yellow", metallic=.22, roughness=.18),
        }
        collision_bumpers = {
            "A": box(f"{cp}/A_Cart/Bumper", (collision_cart_start["A"] + .115, 0, .22), (.035, .205, .12), "black", metallic=.62, roughness=.16),
            "B": box(f"{cp}/B_Cart/Bumper", (collision_cart_start["B"] - .115, 0, .22), (.035, .205, .12), "black", metallic=.62, roughness=.16),
        }
        collision_wheels = {
            "A": [cylinder(f"{cp}/A_Cart/Wheel{index}", (collision_cart_start["A"] + dx, y, collision_wheel_z), collision_wheel_radius, .038, "black", quat_x(math.pi / 2), metallic=.72, roughness=.19) for index, (dx, y) in enumerate(((-.075, collision_wheel_y[0]), (-.075, collision_wheel_y[1]), (.075, collision_wheel_y[0]), (.075, collision_wheel_y[1])))],
            "B": [cylinder(f"{cp}/B_Cart/Wheel{index}", (collision_cart_start["B"] + dx, y, collision_wheel_z), collision_wheel_radius, .038, "black", quat_x(math.pi / 2), metallic=.72, roughness=.19) for index, (dx, y) in enumerate(((-.075, collision_wheel_y[0]), (-.075, collision_wheel_y[1]), (.075, collision_wheel_y[0]), (.075, collision_wheel_y[1])))],
        }
        collision_hubs = {
            "A": [cylinder(f"{cp}/A_Cart/Hub{index}", (collision_cart_start["A"] + dx, y, collision_wheel_z), .030, .042, "white", quat_x(math.pi / 2), metallic=.92, roughness=.12) for index, (dx, y) in enumerate(((-.075, collision_wheel_y[0]), (-.075, collision_wheel_y[1]), (.075, collision_wheel_y[0]), (.075, collision_wheel_y[1])))],
            "B": [cylinder(f"{cp}/B_Cart/Hub{index}", (collision_cart_start["B"] + dx, y, collision_wheel_z), .030, .042, "white", quat_x(math.pi / 2), metallic=.92, roughness=.12) for index, (dx, y) in enumerate(((-.075, collision_wheel_y[0]), (-.075, collision_wheel_y[1]), (.075, collision_wheel_y[0]), (.075, collision_wheel_y[1])))],
        }
        # A shallow collar bridges the deck and the interchangeable brass mass.  The
        # collar is deliberately visible so the mass reads as mounted to the cart.
        collision_payload_mounts = {
            "A": cylinder(f"{cp}/A_Cart/PayloadMount", (collision_cart_start["A"], 0, .3485), .078, .012, "steel", metallic=.82, roughness=.16),
            "B": cylinder(f"{cp}/B_Cart/PayloadMount", (collision_cart_start["B"], 0, .3485), .078, .012, "steel", metallic=.82, roughness=.16),
        }
        # The default 200 g payload starts exactly on the collar top (no visual gap).
        collision_mass_a = cylinder(f"{cp}/A_Cart/Payload", (collision_cart_start["A"], 0, .3770), .070, .045, "brass", metallic=.86, roughness=.19)
        collision_mass_b = cylinder(f"{cp}/B_Cart/Payload", (collision_cart_start["B"], 0, .3770), .070, .045, "brass", metallic=.86, roughness=.19)
        collision_identity_quat = np.array([1.0, 0.0, 0.0, 0.0])


        def _nearest_mass_level(mass_g: int) -> int:
            return min(collision_mass_specs, key=lambda level: abs(level - int(mass_g)))


        def update_collision(
            mass_a_g: int = 200,
            mass_b_g: int = 200,
            x_a: float = collision_cart_start["A"],
            x_b: float = collision_cart_start["B"],
        ) -> None:
            collision_a.set_world_pose(np.array([x_a, 0.0, .22]), collision_identity_quat)
            collision_b.set_world_pose(np.array([x_b, 0.0, .22]), collision_identity_quat)
            for name, x in (("A", x_a), ("B", x_b)):
                collision_cart_decks[name].set_world_pose(np.array([x, 0.0, .325]), collision_identity_quat)
                collision_underframes[name].set_world_pose(np.array([x, 0.0, .145]), collision_identity_quat)
                collision_accents[name].set_world_pose(np.array([x, -.101, .245]), collision_identity_quat)
                bumper_x = x + (.115 if name == "A" else -.115)
                collision_bumpers[name].set_world_pose(np.array([bumper_x, 0.0, .22]), collision_identity_quat)
                collision_payload_mounts[name].set_world_pose(np.array([x, 0.0, .3485]), collision_identity_quat)
                for wheel, (dx, y) in zip(collision_wheels[name], ((-.075, collision_wheel_y[0]), (-.075, collision_wheel_y[1]), (.075, collision_wheel_y[0]), (.075, collision_wheel_y[1]))):
                    wheel.set_world_pose(np.array([x + dx, y, collision_wheel_z]), quat_x(math.pi / 2))
                for hub, (dx, y) in zip(collision_hubs[name], ((-.075, collision_wheel_y[0]), (-.075, collision_wheel_y[1]), (.075, collision_wheel_y[0]), (.075, collision_wheel_y[1]))):
                    hub.set_world_pose(np.array([x + dx, y, collision_wheel_z]), quat_x(math.pi / 2))
            for payload, mass_g, x in (
                (collision_mass_a, mass_a_g, x_a),
                (collision_mass_b, mass_b_g, x_b),
            ):
                radius, height = collision_mass_specs[_nearest_mass_level(mass_g)]
                # Deck top is .3425 m; the collar occupies .3425-.3545 m, so every
                # selectable payload starts exactly on the collar instead of floating.
                payload.set_world_pose(np.array([x, 0.0, .3545 + height / 2]), collision_identity_quat)
                payload.set_local_scale(np.array([radius / .070, radius / .070, height / .045]))
        self._update=lambda state: update_collision(
            int((state.get("configured") or state.get("last_collision") or {}).get("mass_a_g", 200)),
            int((state.get("configured") or state.get("last_collision") or {}).get("mass_b_g", 200)),
            float((state.get("replay_pose") or {}).get("x_a", collision_cart_start["A"])),
            float((state.get("replay_pose") or {}).get("x_b", collision_cart_start["B"])),
        )

        self._scene_state = {}
        self._panel = None
        self._stage = context.stage
        self._panel_root = context.root(self.task_id)
        self.reset()
    def reset(self):
        self._update({})
    def sync(self,scene_state):
        self._scene_state = scene_state or {}
        self._update(self._scene_state)
    def apply_tool(self,name,arguments,result,scene_state):
        if result.get("success"): self.sync(scene_state)
    def camera_view(self,view):
        if view == "collision_replay":
            if self._panel is not None:
                self._panel.show("overview", self._scene_state)
            return ([1.5, -3.0, 2.25], [0., 0., .72])
        if view == "overview":
            if self._panel is not None:
                self._panel.show(view, self._scene_state)
            return self.overview_camera
        from .visual_lab import CollisionVisualLab
        if view not in CollisionVisualLab.views:
            raise ValueError("Unknown instrument view")
        if self._panel is None:
            from .instrument_panel import InstrumentPanel
            self._panel = InstrumentPanel(self._stage, self._panel_root)
        self._panel.show(view, self._scene_state)
        return self._panel.camera
    def update_animation(self):
        return None

    def begin_capture_replay(self):
        self._replay_state = dict(self._scene_state.get("last_collision") or {})

    def capture_at(self, time_s):
        """Replay this trial's velocities with the bumper faces meeting at x=0.

        The 2.4 s shot is a local window around impact, not a launch from the
        track ends. Positions and velocities use metres and seconds unchanged.
        """
        t = max(0.0, min(float(time_s), 2.4))
        contact = 1.2
        replay = self._replay_state.get("replay")
        if not replay:
            raise ValueError("A completed collision is required for replay")
        prefix = "" if t < contact else "post_"
        dt = t - contact
        # Bumper offset .115 plus half its .035 width.
        x_a = -.1325 + float(replay[prefix + "velocity_a_m_s"]) * dt
        x_b = .1325 + float(replay[prefix + "velocity_b_m_s"]) * dt
        state = dict(self._scene_state)
        state["replay_pose"] = {"x_a": x_a, "x_b": x_b}
        self._update(state)

    def end_capture_replay(self):
        self._update(self._scene_state)

def create_scene(context):
    return Collision1DIsaacScene(context)
