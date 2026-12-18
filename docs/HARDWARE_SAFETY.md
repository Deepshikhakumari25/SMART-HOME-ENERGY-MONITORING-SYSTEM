# Hardware Safety

> **STOP.** Mains electrical work is dangerous and often illegal for
> unlicensed persons. Installation of the energy meter into your home's
> distribution board **must be performed by a qualified electrician**.
> This document describes safety principles, not installation instructions.

## Hazards

- Direct contact with mains voltage (120/230 V) can kill or cause severe
  burns.
- Incorrect meter wiring can damage the meter, the ESP32, or create shock
  hazards.
- RS-485 wiring mistakes can cause ground loops; without isolation, fault
  energy can reach the ESP32 and anything connected to it (including you).

## Rules for this project

1. **Never** expose or directly handle mains conductors as part of this
   project or its documentation.
2. The meter's measurement inputs (voltage/current terminals) are wired by
   the electrician inside the distribution board — not by the student.
3. The student-facing wiring is limited to the **low-voltage RS-485 side**:
   A/B (or D+/D-) and GND between meter and transceiver, and 3.3/5 V logic
   to the ESP32.
4. Use an **isolated** RS-485 transceiver between meter and ESP32 wherever
   possible.
5. Do not attempt to calibrate, open, or modify the meter's mains
   compartment.
6. Treat cumulative energy (`energy_kwh`) as billing-relevant data only
   after the installation is verified by a professional. This project makes
   no accuracy guarantee.

## Verification checklist before powering logic side

- [ ] Electrician confirms meter wiring and CT polarity (if used).
- [ ] RS-485 A/B are not swapped (swap if no response).
- [ ] ESP32 and transceiver powered from a separate, isolated supply.
- [ ] No exposed mains voltage on the RS-485 or logic wiring.
- [ ] First power-on done with meter and logic on separate supplies while
      monitoring temperatures.
