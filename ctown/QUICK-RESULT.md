# Plain-language result

We connected the official C-Town water-network model to a small hourly control loop. The PC receives T1 tank level through the existing three-board/Pi MQTT path, decides whether pump PU2 should run, confirms the command through a board echo, and then advances the simulated network. The other boards carry pump status and a downstream pressure reading. These are three separate endpoint roles fed by one simulator, not independent field sensors.

In one generated 24-hour test, a sudden false high tank reading made the ordinary pump rule turn PU2 off too early. The simulated tank fell to its physical minimum and accumulated 5.43 m·h below the selected warning level. Two simple alarm responses avoided that warning-band violation and reduced estimated unmet customer demand from 28.52 to 25.40 m³, but ran PU2 for 11 more hours. They made the same decisions, so this test cannot say which response is better. Missing data and a 20% demand increase did not cause a warning-band violation in the tested state. Clean runs caused no extra pump runtime under either response.

The three boards and Pi successfully relayed clean and biased software-origin messages with no one-second echo deadline misses in the saved pilot. No real tank, pump or customer was affected. The result shows that this setup can measure **simulated physical outcomes** of a mitigation decision. It does not establish a robust defense or a novel method. The next useful test is a gradual false reading that stays below the simple alarm's rate threshold, compared with a conventional model-based estimator.

For methods, limitations and all 24-hour trajectories, see [report.md](report.md) and [results/pilot1](results/pilot1).
