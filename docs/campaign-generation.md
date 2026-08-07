# Fast social campaign generation

RuinedFooocus includes a **Flux 2 Campaign** performance mode for rapid social
media exploration. It uses the same FLUX.2 Dev NVFP4 model, 1024-class output,
guidance, Euler sampler, and resolution-adaptive schedule as **Flux 2 Dev**, but
runs 32 instead of 50 denoising steps. That removes 36% of the sampling work
while retaining substantially more refinement than a 4-8 step turbo workflow.

Use **Flux 2 Campaign** while exploring compositions, colors, and campaign
variants. Switch selected seeds to **Flux 2 Dev** when maximum fine texture is
worth the extra time, especially for cover art or crops with small faces.

The runtime also accelerates both modes without changing final image pixels:

- Progressive previews are rendered at eight evenly spaced milestones instead
  of decoding and rewriting a JPEG on every sampling step. Progress still
  updates on every step and the completed image is always decoded at full
  quality.
- CUDA's reusable allocation cache stays warm between queued jobs. This avoids
  needless GPU reallocations during a campaign session; model management still
  unloads weights when VRAM is actually needed. Set `warm_cuda_cache` to
  `false` in the active settings file when the GPU must be yielded to another
  application between RuinedFooocus jobs.

Campaign-friendly sizes include 1024x1024 (1:1), 896x1120 (4:5), 1344x768
(16:9), and 768x1344 (9:16). Generate at the intended aspect ratio instead of
cropping later so the model can compose around caption-safe space.
