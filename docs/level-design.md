# CatHunter campaign audit

The design draws on Maddy Thorson's [Designing Celeste workshop](https://www.gdcvault.com/play/1024307/Level-Design-Workshop-Designing-Celeste), with [this analysis of readable routes, alternate solutions, and safety](https://primedpixel.co.uk/blog/essays/lessons-ive-learnt-from-celestes-level-design/). The adaptation here uses short, readable challenges with places to observe and recover before adding pressure.

| Stage | Learning sequence | Recovery |
| --- | --- | --- |
| 1. Sewer Awakening | Walk and hold jump; follow ascending ledges; explore the fish detour; then bite a vent and dash across hazards. | Safe floor beneath the first jumps, two food bowls, broad landings, no water timer. |
| 2. The Pump Room | Board a crate, jump to bite the fish above the high pipe, then open the bridge with the valve. | Food bowls on both sides of the room and low rails in the dry channels let the cat recover from a fall. |
| 3. The Rat Nest | Practice wall kicks; rest on three pipe shelves; bite into a fish alcove; descend to a bowl; cross static ledges; face the Sewer Brute. | Safe floor under the practice shaft, shelves that refill movement resources, a clear return from the fish, a bowl before the boss. |

| 4. Abandoned Subway | Train roofs cross spike beds. A short stair of rails leads back to the overhead fish. | The last lift has its own lane and a checkpoint before the paired beams. The exit deck admits jumps from below. |
| 5. Toxic Factory | Opposing belts lead into a high route over a dry service channel. A lift leads to the fish vent. | The lever has a solid perch. Its bridge lines up with the open gate. |
| 6. The Ventilation Tower | Fan shafts carry the cat between broken catwalks and a turbine hall. | Separate lift and crumble lanes provide a way out after the fight. |
| 7. Neon Rooftops | Learn a balloon launch, then use one to reach the high apartment vent. | The platform outside the vent meets its floor. An extra rail catches short jumps on the way to the exit. |
| 8. The Mutation Laboratory | Reach the first console, climb to the fish, drop through the rail, then cross the second security bay. | Two console perches, an opening under the first vent and a clear approach to the last gate make the unlock sequence visible. |
| 9. Laboratory Meltdown | Wall kicks lead to a fish and an arena with two overhead escape routes. | The laser is past the boss. A checkpoint separates the escape from the final jump. |
| 10. Rocket Facility | Lift routes meet a vent on the left side of the fish alcove. | A checkpoint overlooks the gantry before the fight. A return shelf leads to the exit. |
| 11. The Launch Tower | Cross the jet stream, chain orbs and transfer between lifts. | A low rail and second bowl give shelter from the wind. The cargo lift has a clear path. |
| 12. Rocket Escape | The rocket climbs above the clouds. A violet field introduces longer arcs before the Flight Commander. | The field starts at a bowl and extends to the recovery rail beyond the arena. |
| 13. Orbital Station | Low gravity changes the timing of the familiar shaft. Debris and orbs lead to the fish. | A bowl sits before the shaft and thin steps lead up to the docking hatch. |
| 14. The Cosmic Hive | A stronger gravity change gives way to a balloon and orb combination. | The approach to the fish has a resting shelf and a quiet overlook beyond the second bowl. |
| 15. The Rat Emperor | The last updraft leads past the fish to an airborne fight. Follow the defeated Emperor to the hatch for the finale. | A bowl before the spikes shortens retries. Three extra footholds appear as the Emperor rises. |

## Visual progression

Moss caps, orange steel, pink roof edges, white gantries and cyan orbital plates identify solid landings. Thin rails allow a downward jump. Dotted lines show moving tracks, gold arrows mark unused bowls and rising chevrons mark open exits. A pale rim keeps the cat visible on dark backgrounds.

The six bosses wait for the approach to the arena before attacking. A 0.30 second warning leads into each attack. The five ground bosses share a combat pattern, with distinct colors, equipment and arenas. The Emperor has a separate airborne phase.

Each of the 14 transitions takes 2.65 seconds. The cat pushes off three walls as the old room scrolls down and the new one arrives. The equipped skin, altitude and cumulative hunt count carry through. The run clock pauses during the shot. Space, Enter or a tap skips it.

## Recovery and rewards

Stages 2 and 5 use dry channels with low recovery ledges. The crate and valve bridge remain in the pump room. Fixed acid pools and spikes still mark dangerous falls.

The ten exposed fish are above or just beyond their old platforms. The other five sit in vent pockets. A bite hooks a fish, and landing anywhere except a crumbling block banks it. Returning to a checkpoint sends an unbanked fish home. Saves recognize the stage of each catch even when its coordinates change.

Elevators check the cat’s feet against the previous deck position and carry the rider to the new collision surface. Jumping releases the rider. The tests cover all eight vertical tracks at 30 and 60 frames per second.

## Verification

Run `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy uv run python -m unittest discover -s tests -v`.

The first three route tests use the game's fixed-step physics and normal input states, without teleporting between jumps. They bank each early fish and reach each exit. The pump room route opens the valve and rests on the low deck for ten seconds. The wall-kick route rests on every teaching shelf without grabbing or dashing up the shaft.

Stages 4–15 use recorded control sequences in [campaign_inputs.json](../tests/campaign_inputs.json). A number gives the hold duration in frames at 60 Hz, followed by direction letters, J for jump, X for dash and B for bite. A dash after the number releases all controls. The runs activate the switches, bank each fish and reach the exit without hazard damage. Recheck these recordings when movement timing or layouts change.

Traversal tests remove enemies to isolate geometry and timing; combat and boss behavior have separate tests. The ascent checks cover each stage change, the run clock, landing support and skips before and after the room changes. These checks establish feasible routes and recovery behavior, while human playtesting is still useful for judging difficulty and how quickly players notice a route.

Moving platform clearance is checked over the entire track in every stage. The subway, factory, launch facility and orbital station lifts were shifted away from terrain, and the mutation lab's exit has an accessible gate opening and approach ledge.
