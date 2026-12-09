# Kodak JPEG and WebP rate–distortion benchmark

This workflow measures how much image detail JPEG and WebP preserve for a given encoded file size. It uses the 24 Kodak Lossless True Color images at their native dimensions. Each codec processes 19 quality settings per image, from 5 to 95 in steps of 5.

![Six sample input photographs from the Kodak Lossless True Color Image Suite](assets/kodak-inputs.jpg)

These six thumbnails illustrate the 24-photo test set. The benchmark uses the original images at native resolution. Photo credit: Kodak Lossless True Color Image Suite, distributed by Rich Franzen.

## Authors, references, and licenses

- Jean Bégaint, Fabien Racapé, Simon Feltman, and Akshay Pushparaja, “CompressAI: a PyTorch Library and Evaluation Platform for End-to-End Compression Research,” arXiv (2020). The archived JPEG and WebP curves provide comparison data. [arXiv:2011.03029](https://arxiv.org/abs/2011.03029)
- Johannes Ballé, David Minnen, Saurabh Singh, Sung Jin Hwang, and Nick Johnston, “Variational Image Compression with a Scale Hyperprior,” ICLR (2018). This paper gives the learned compression benchmark context for the Kodak rate–distortion evaluation. [OpenReview](https://openreview.net/forum?id=rkcQFMZRb)
- The source photos are the Kodak Lossless True Color Image Suite, distributed by Rich Franzen. The download page describes the images as available for unrestricted use. [Dataset and attribution](https://r0k.us/graphics/kodak/)

## Workflow and outputs

The preparation activity downloads and decodes the input PNGs. Two independent activities encode and decode the same RGB inputs using Pillow, one for JPEG and one for WebP. They can run concurrently on two CPU slots. The final activity waits for both, checks that all 456 image–quality combinations exist for each codec, and averages bitrate and PSNR by quality.

Bitrate includes the actual encoded file headers and is reported in bits per source pixel. PSNR uses squared error over all three decoded RGB channels and an 8-bit peak of 255. Compare codecs at the same bitrate because the quality settings are codec-specific.

The activities emit per-image CSVs with encode and decode times, aggregate CSV curves, and a PNG chart. The benchmark uses Pillow 11.3.0 from a pinned Python image, while the archived CompressAI result records Pillow 7.1.2. The archive is a comparison reference for this implementation rather than an assertion that the codec builds match.

## Run locally

Generate the import definition with `python3 scripts/create_workflow.py > workflow.json`. Import it into an AkôFlow daemon with a local Docker runtime named `community-apls-local`. Give each activity one CPU and up to 512 MiB of RAM. The stage activity needs HTTPS access to the Kodak mirror. On a two-slot plan, put the JPEG and WebP tasks on separate slots and schedule the aggregate task after both. The image recipe pins Python by digest and Pillow by version.

## Measured results

Run `kodak-one-slot-v2` completed all four activities on the local Docker daemon. Each codec produced 456 measurements. Over the 19 archived quality points, JPEG differed by at most 0.133 dB and 0.277% in bitrate. WebP differed by at most 0.000000102 dB, with bitrate agreement to floating-point precision.

![Measured JPEG and WebP rate–distortion curves on the Kodak suite](assets/rate-distortion.png)

Each point averages the 24 image bitrates and RGB PSNR values at one encoder quality setting. Compare the curves within their shared bitrate range.

## Two-slot execution

Run `kodak-two-slot-v2` completed all four activities. The JPEG and WebP intervals overlapped by 10.69 seconds. The aggregate waited for both codecs.

![Observed two-slot JPEG and WebP activity timeline](assets/activity-timeline.png)
