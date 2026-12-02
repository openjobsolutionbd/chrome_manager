# Section 4: Display / Pixel Safe

Script version: 4.0.0

## Display independence
UIA target selection semantic/structural হবে। Screen coordinate, monitor dimensions, DPI এবং cached pixel geometry target reject করার কারণ হবে না।

## Independence
Section 4 runtime-এ Section 3-এর file import/call করবে না।

## Required tests
100%, 125%, 150% Windows scaling; low/high resolution; single/multiple monitor; Continue/Try again detection; limit detection।