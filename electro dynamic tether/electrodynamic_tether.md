# Electrodynamic Tether (EDT)

## Overview

Electrodynamic tethers (EDTs) are long conducting wires deployed from tether satellites that operate on electromagnetic principles. They can function as **generators** (converting kinetic energy to electrical energy) or as **motors** (converting electrical energy to kinetic energy). The fundamental principle is that electric potential is generated across a conductive tether by its motion through a planet's magnetic field.

## Physical Principles

### Motional Electromotive Force (EMF)

When a tether moves through a magnetic field, an electromotive force (EMF) is induced according to **Faraday's Law of Induction**:


EMF = (v × B) · L


Where:
- **v** = velocity of the tether through the magnetic field
- **B** = magnetic field strength
- **L** = length of the tether
- **×** denotes the cross product

### Lorentz Force

When current flows through the tether in the presence of a magnetic field, a force is generated according to the **Lorentz force equation**:


F = I × L × B


Where:
- **F** = force on the tether
- **I** = current flowing through the tether
- **L** = length of the tether
- **B** = magnetic field strength

## Operating Modes

### 1. Generator Mode (De-orbit/Power Generation)
- The tether naturally generates EMF as it orbits through Earth's magnetic field
- Electrons are collected at one end and returned to the ionosphere at the other
- This creates a drag force that can de-orbit spacecraft
- No external power supply needed
- Used for orbital decay and power generation

### 2. Motor Mode (Boost/Thrust)
- An external High Voltage Power Supply (HVPS) is connected to the tether
- The power supply voltage must exceed the motional EMF and be opposite in polarity
- Current is driven in the opposite direction to generator mode
- Creates a thrust force that can raise or maintain orbits
- Requires onboard power but produces propellant-free propulsion

## Key Advantages

1. **Propellant-Free**: No chemical fuel required; momentum exchanged with planetary magnetosphere
2. **Cost-Effective**: Potential to significantly reduce space travel costs
3. **Dual-Purpose**: Can generate power while performing orbital maneuvers
4. **Long Operational Life**: No consumables to deplete
5. **Scalable**: Can be adapted for various spacecraft sizes

## Applications

### Orbital Mechanics
- **ISS Reboost**: Maintain International Space Station altitude without chemical propellant
- **Orbital Debris Removal**: Deorbit defunct satellites and space debris
- **Satellite Boost**: Raise or lower satellite orbits
- **Momentum Exchange**: Transfer momentum between spacecraft

### Power Generation
- **In-situ Power**: Generate electrical power while in orbit
- **Microgravity Experiments**: Power space station experiments

### Communication
- **ULF/ELF/VLF Antennas**: Use tether as communication antenna
- **Radiation Belt Studies**: Investigate Earth's magnetosphere

## Notable Missions

### TSS-1 and TSS-1R (Tethered Satellite System)
- Early NASA experiments demonstrating tether technology
- Deployed from Space Shuttle

### Plasma Motor Generator (PMG)
- NASA experiments with plasma contactors
- Demonstrated current collection from ionosphere

### ProSEDS (Propulsive Small Expendable Deployer System)
- 5 km tether deployed at 300 km altitude
- Generated EMF of 35-250 V/km
- Successfully demonstrated de-orbit capability

### TEPCE (Tether Electrodynamics Propulsion CubeSat Experiment)
- 3U CubeSat developed by US Naval Research Laboratory
- One of the first self-contained electrodynamic propulsion spacecraft
- Demonstrated feasibility of EDT for small satellites

## Technical Challenges

1. **Current Collection**: Efficient electron collection from ionosphere
2. **Plasma Contactors**: Devices needed to emit/collect electrons
3. **Arcing**: Electrical arcing between tether and plasma
4. **Attitude Control**: Maintaining proper tether orientation
5. **Micrometeoroid/Debris**: Tether vulnerability to impacts
6. **Tether Deployment**: Precise deployment and control of long conductors
7. **Insulation**: Managing electrical insulation along tether length

## Typical Parameters (Earth Orbit)

- **Altitude**: 300-400 km (typical low Earth orbit)
- **Magnetic Field**: 0.18-0.32 Gauss (at 300 km, up to 40° inclination)
- **Orbital Velocity**: ~7,500 m/s
- **Tether Length**: 1-20 km (depending on mission)
- **Generated EMF**: 35-250 V/km
- **Current**: Typically 0.1-1 Ampere
- **Thrust**: Proportional to current and magnetic field strength

## Future Prospects

- **Debris Removal**: Active deorbiting of space debris
- **Lunar/Planetary Applications**: EDT systems for other celestial bodies
- **Autonomous Spacecraft**: Self-powered orbital maneuvering
- **Space Infrastructure**: Maintaining mega-constellations and space stations
- **Cost Reduction**: Making space access more economical

## References

- Wikipedia: Electrodynamic Tether - https://en.wikipedia.org/wiki/Electrodynamic_tether
- NASA TEPCE Mission - https://www.nasa.gov/smallsat-institute/community-of-practice/tether-electrodynamics-propulsion-cubesat-experiment-tepce/
- NASA Technical Reports Server (NTRS) - Electrodynamic Tether System Studies
