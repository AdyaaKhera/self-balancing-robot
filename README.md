<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:1B1240,50:4B3BB8,100:E8DCC0&height=220&section=header&text=Self-Balancing%20Robot&fontSize=60&fontColor=ffffff&fontAlignY=38&desc=A%20Two-Wheeled%20Robot%20on%20a%20Raspberry%20Pi%20Pico&descAlignY=60&descSize=17&animation=fadeIn" width="100%" alt="Self-Balancing Robot banner"/>

<a href="https://github.com/AdyaaKhera/self-balancing-robot">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=20&pause=1000&color=6A5AE0&center=true&vCenter=true&width=640&lines=Two+wheels+and+one+tilt+sensor;MicroPython+on+a+Raspberry+Pi+Pico;Corrects+its+lean+100+times+a+second;Every+tuning+run+logged;Longest+balance+so+far%3A+26.6+seconds" alt="Project capabilities" />
</a>

<br/>

![Board](https://img.shields.io/badge/Board-Raspberry_Pi_Pico-4B3BB8?style=for-the-badge&logo=raspberrypi&logoColor=white)
![Language](https://img.shields.io/badge/Language-MicroPython-1B1240?style=for-the-badge&logo=micropython&logoColor=white)
![Sensor](https://img.shields.io/badge/Sensor-MPU6050-4B3BB8?style=for-the-badge)
![Actuation](https://img.shields.io/badge/Actuation-2_FS90R_Servos-1B1240?style=for-the-badge)
![Control](https://img.shields.io/badge/Control-PD-8C7A4F?style=for-the-badge)
![Status](https://img.shields.io/badge/Status-In_Progress-6A5AE0?style=for-the-badge)

**[Overview](#overview)** · **[Demonstration](#demonstration)** · **[How It Works](#how-it-works)** · **[What I Tried](#what-i-tried)** · **[Wiring](#wiring)** · **[Setup](#installation-and-setup)** · **[Known Limitations](#known-limitations)** · **[Contributing](#contributing)**

</div>

---

## Overview

> A tall body on two wheels always wants to fall over. This robot measures its tilt and drives its wheels toward the fall, which brings the wheels back under the body. It runs on a Raspberry Pi Pico with an MPU6050 sensor and two small continuous-rotation servos.

**This project is still in the works.** It balances for a few seconds at a time, and up to 26.6 seconds so far, but it still falls. If you want to help or you find a fault, please [open a pull request](#contributing).

<table>
<tr>
<td align="center" width="25%"><b>Tilt Sensing</b><br/><sub>Combines a gyroscope and an accelerometer into one steady angle</sub></td>
<td align="center" width="25%"><b>PD Control</b><br/><sub>Wheel speed depends on how far and how fast it is falling</sub></td>
<td align="center" width="25%"><b>Safe Start</b><br/><sub>Motors stay off until it is held still near its balance point</sub></td>
<td align="center" width="25%"><b>Logged Runs</b><br/><sub>The log of every tuning run from 5 to 27 is included</sub></td>
</tr>
</table>

---

## Demonstration

<div align="center">

<img src="media/balancing.webp" width="720" alt="Two clips side by side of the robot standing on two wheels on a wood floor"/>

*Two short balancing clips, side by side, sped up 1.5x. My hand lets go at the start of each one.*

</div>

---

## How It Works

The code repeats this loop 100 times a second:

```mermaid
flowchart LR
    A(["MPU6050"]) --> B["Combine gyro and<br/>accelerometer into<br/>one angle"]
    B --> C["Compare with the<br/>balance angle"]
    C --> D["PD control<br/>sets wheel speed"]
    D --> E["Servos drive<br/>toward the fall"]
    E --> A
    C -- "over 35 degrees off" --> F["Motors off"]

    style A fill:#4B3BB8,stroke:#E8DCC0,color:#fff
    style D fill:#1B1240,stroke:#E8DCC0,color:#fff
    style F fill:#8C7A4F,stroke:#E8DCC0,color:#fff
```

- **Angle:** The gyroscope reacts fast but drifts, and the accelerometer is steady but noisy. A complementary filter takes 99% from the gyroscope and 1% from the accelerometer.
- **Balance angle:** This robot balances at a reading of about 33 degrees, not 0, because the sensor and the battery pack don't sit straight above the wheels.
- **Correction:** `KP` reacts to how far it has leaned and `KD` to how fast it is leaning.
- **Starting and stopping:** It has to be held within 8 degrees of the balance angle for half a second before the motors turn on. They turn off again past 35 degrees.

---

## What I Tried

### First version: Arduino Uno and L298N

<img src="media/first-prototype.jpg" width="480" alt="The first prototype: a LEGO frame with an Arduino Uno on top and two yellow gear motors"/>

- **What's wrong:** The motor driver's light came on, but the motors never moved.
- **What I did:** I rebuilt it around a Raspberry Pi Pico and two FS90R servos. These need no motor driver, because the Pico can control them directly.

### Second version: Raspberry Pi Pico

<img src="media/pico-build.jpg" width="480" alt="The Pico version from above: a breadboard with the Pico and sensor next to four AA batteries"/>

These are the runs that taught me the most. "Longest" is the longest single stretch with the motors balancing, and "Total" adds up every stretch in the run.

| Run | What changed | `KP` / `KD` | Balance angle | Longest | Total |
|:--:|:--|:--:|:--:|:--:|:--:|
| 5 | Wrong balance angle, so the motors never turned on | 0.05 / 0.005 | 5 | 0 s | 0 of 40 s |
| 7 | Measured the real balance angle | 0.05 / 0.005 | 38.5 | 7.4 s | 9.8 of 40 s |
| 10 | Moved the battery pack, measured again | 0.08 / 0.008 | 22 | 3.2 s | 6.0 of 40 s |
| 11 | Stronger corrections | 0.12 / 0.012 | 22 | 17.2 s | 18.6 of 40 s |
| 16 | Trusted the gyroscope more | 0.12 / 0.012 | 22 | 18.6 s | 28.4 of 39 s |
| 21 | Raised the battery pack | 0.08 / 0.008 | 31.5 | 25.8 s | 25.8 of 40 s |
| 22 | Adjusted the balance angle | 0.08 / 0.008 | 33 | **26.6 s** | 49.4 of 90 s |
| 26 | Stronger corrections again | 0.12 / 0.012 | 33 | 14.0 s | **58.0 of 90 s** |

**What helped**

- **Raising the battery pack.** A higher weight falls more slowly, which gives the servos more time to react.
- **Stronger corrections.** The weak early settings reacted too late.
- **Finding the real balance angle.** Every time the battery pack moves, the angle has to be measured again.

**What didn't help**

- Updating the servos 100 times a second instead of 50
- Adding an integral term, which overshot
- Taping the USB cable lower on the body

Runs with the same settings can differ a lot. Runs 11 and 15 used the same `KP`, `KD` and balance angle, and their longest stretches were 17.2 and 5.2 seconds. My hand was also close by to catch the robot and sometimes touched it, so treat these numbers as a guide. The full logs are in [`logs/`](logs).

---

## Wiring

| Part | Connects to |
|:--|:--|
| MPU6050 SDA / SCL | `GP4` / `GP5` |
| MPU6050 VCC / GND | `3V3` / `GND` |
| Left servo signal | `GP14` |
| Right servo signal | `GP15` |
| Both servo power wires | AA pack + and - |
| AA pack - | Also to a Pico `GND` |

The Pico is powered over USB. Don't connect the AA pack's + to the Pico: four fresh AAs can go over its 5.5 V limit.

---

## Hardware

| Component | Role |
|:--|:--|
| Raspberry Pi Pico | Runs the balancing code |
| MPU6050 | Gyroscope and accelerometer |
| 2 x FS90R continuous-rotation servos | Drive the wheels |
| 4 x AA batteries | Servo power |
| LEGO parts | Hold the servos and wheels |
| Breadboard and jumper wires | Body and connections |

---

## Installation and Setup

### Step 1: Copy the Files

Put MicroPython on the Pico, then copy the files over with [mpremote](https://docs.micropython.org/en/latest/reference/mpremote.html):

```bash
mpremote cp balance.py main.py :
mpremote
```

`main.py` keeps the motors off when the Pico powers up.

### Step 2: Find the Balance Angle

At the `>>>` prompt, hold the robot on its wheels where it feels balanced, and note the angle it prints:

```python
import balance
balance.check()          # prints the angle for 10 seconds, motors off
```

Set `TARGET` in `balance.py` to that angle and copy the file over again. Mine is 33, and yours will be different.

### Step 3: Balance

Keep the robot still while it calibrates, then hold it upright until it prints `ARMED` and let go.

```python
balance.run()                      # uses the settings in balance.py
balance.run(kp=0.12, kd=0.012)     # try other settings without editing the file
```

<details>
<summary><b>Tunable values</b></summary>

<br/>

| Value in `balance.py` | Purpose |
|:--|:--|
| `TARGET = 33.0` | The angle where the robot balances |
| `KP = 0.08` | How hard it reacts to the size of the lean |
| `KD = 0.008` | How hard it reacts to the speed of the lean |
| `ALPHA = 0.99` | How much it trusts the gyroscope |
| `STOP_LEFT`, `STOP_RIGHT = 1500` | Adjust if a wheel creeps when it should be still |
| `BALANCE_SIGN = 1` | Set to `-1` if the wheels drive away from the lean |
| `FALL_ANGLE = 35` | How far it can lean before the motors turn off |

</details>

---

## Known Limitations

- **It still falls.** The longest stretch so far is 26.6 seconds.
- **Slow servos.** FS90R servos react slowly, and they can creep when told to stop.
- **Tethered.** The USB cable plugs in at the top of the robot, where a small tug has the most effect.
- **Doesn't know its position.** There are no wheel encoders, so it can't tell when it is rolling away.

---

## Future Improvements

- Run without the USB cable
- Faster motors with encoders
- A stiffer frame, so the balance angle stays the same between runs

---

## Contributing

Want to help, or found a fault in the code, the wiring or this README? Please open a [pull request](https://github.com/AdyaaKhera/self-balancing-robot/pulls) with the change and a short note on what it does or what was wrong.

---

## Repository Structure

```text
self-balancing-robot/
├── balance.py    # Tilt sensing, balancing and all the settings
├── main.py       # Keeps the motors off at power-up
├── logs/         # Output from tuning runs 5 to 27
├── media/        # Clip and photos used in this README
└── README.md
```

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:E8DCC0,50:4B3BB8,100:1B1240&height=120&section=footer" width="100%" alt=""/>
