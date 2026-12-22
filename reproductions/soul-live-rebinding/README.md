# SOUL requalifies an opaque sensor binding during live motion

The published WEAK Scope runs beneath a generated observation adapter. The adapter changes receiver order, delays and offsets, later restores the previously acquired binding, and omits one sensor on two successive receipts. One ordinary actuation is missing from the command trace. The learner gets the advertised symbols, the ordinary sensor slots, a cumulative supplied-energy count and the total actuation depth. The adapter exposes no change marker. A separate diagnostic request can obtain a truthful stationary-binding lease that fixes the current adapter through a specified future depth. It supplies no receiver role or epoch identity. The source contact law and command polarity stay fixed.

An earlier cold channel establishes the original binding and exact scale using the [opaque Scope study](../soul-opaque-scope-rebinding/). The same published source is reacquired for this replay. The inherited symbolic contact projections and hinge law compute all reachable motions in the live channel. No new law is fitted during the repair.

## Partial observation and live inquiries

The change in depth and supplied energy bounds the count of unseen commands. For the actual one-command gap, the learner includes either hidden label and either order relative to the acknowledged actuation. Each retained motion stores the last three states, which suffice to evaluate the supported delays of zero through two. The previous receiver role is incompatible only when every retained motion disagrees with the visible values. An absent sensor contributes no equality. Outside a valid lease, a matching frame does not eliminate latent motion or authorize the role.

After an incompatibility, the system keeps every permutation and per-sensor delay that could explain the current partial readings. For a fixed candidate trajectory the bias of a visible sensor is determined by the difference between its reading and the candidate spin. An invisible sensor's bias stays free. The planner expands legal short words through the acquired motion and predicts their delayed sensor transcripts. It uses relative values after the first predicted anchor for a sensor whose bias is unknown. Those transcripts partition the candidates conditional on future sensor availability. SOUL sends only the next chosen command and incorporates its actual receipt. It authorizes a binding only when one joint receiver role, offset pair and sufficient motion history survive under the stationary lease.

At depth 5 the old binding failed and the partial frame left 54 joint role histories for three distinct current motions. The attached witness exhibits two different latent motions and biases giving the same readable sensor value. The first diagnostic probe also lacked one sensor. Qualification remained withheld. Three selected probes restored the changed binding at depth 8, including the new receiver axes (0, 1), delays (1, 0) and offsets (53111, −88005).

After the first lease expired, the fully visible depth-10 frame matched the old forecast. A different receiver permutation with adjusted biases explains that entire frame exactly, so SOUL withheld qualification. The returned initial binding became inconsistent with the outgoing role at depth 11. One actively chosen probe requalified the original binding at depth 12 under a new lease. The cached binding is reused only once all other candidates are eliminated by fresh evidence. [Full live decisions and exact witnesses](results.json)

## Verified scope

The live run issues 15 commands to the published process, including four selected diagnostic probes. A separate audit replays the exact issued requests through the native adapter and checks that all ordinary receipts agree byte for byte. The audit verifies the two new certificates and four later held frames against the native hidden resident state and generated role. There are six qualified frames and zero qualified frames outside their stationary leases. The two certificates cover the observed epochs. An unannounced receiver change can preserve a sensor frame, and the acquired readout authority expires at the lease boundary.

The experiment assumes the previously qualified physical law, fixed command polarity and exact supplied-energy semantics. The generated adapter supplies the sensor family, the bounded actuation count and diagnostic stationarity. The ambiguity witnesses expose why the readout alone cannot establish those guarantees.

## Replay

Use Python 3.11 or later, Rust, the published Research reproductions and the published Desktop 0.73.0 source archive. The live protocol emits no native resident states or generated phase flag. These readouts are accessible in the separate audit run after the online decisions are complete. [Published Desktop source](https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.73.0)

```sh
python3.11 -B run_live.py --research /path/to/soul-research/reproductions \
  --archive /path/to/SOULDEX-Desktop-0.73.0-source.tar.gz > local.json
```
