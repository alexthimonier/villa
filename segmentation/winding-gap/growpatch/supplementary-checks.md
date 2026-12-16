# Implementation checks added while the runs were in progress

Before scoring, check all geometry against VC Reader (including any TIFF mask), each fragment UUID against seed_surface_id, the actual runtime settings, and global optimization on every resume. Count the rays that pass the three-voxel check but fall outside the starting gap, and those closer in depth to an endpoint than to the reference. These are exploratory checks. They do not change the original definitions. A zero denominator has no mean.

For a compact offline check, supply local rectangular subsets of the three reference meshes around each group of four outputs and the ray origins. Include all complete reference quads whose XYZ bounding boxes meet the site box expanded by 96 voxels in each direction and a one-cell halo. Save original grid offsets. Validate the measurements against those computed from the full references. Any discrepancy needs investigation.
