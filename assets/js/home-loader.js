// The 3D scene is for large screens. Phones and small tablets get the light page (static layout, no three.js):
// faster to load, nothing to fail on mid-range Android, and the calculator comes first.
if (matchMedia('(min-width: 900px) and (pointer: fine)').matches) import('./home3d.js');
