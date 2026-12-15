SIGMA ?= sigma
PYTHON ?= python3

.PHONY: test smoke demo raster-demo sprites-demo audio-demo scroll-demo modes-demo mwr-demo dma-demo dma-timing-demo satb-demo dma-window-demo vram-demo play public-test benchmark

benchmark:
	$(PYTHON) tools/benchmark.py --sigma $(SIGMA)

test:
	$(SIGMA) tests/run.fs
	$(SIGMA) tests/host-audio.fs
	$(SIGMA) tests/wait-guard.fs
	$(SIGMA) tests/poll-guard.fs
	$(SIGMA) tests/spin-loop.fs
	$(SIGMA) tests/render-fast.fs
	$(SIGMA) tests/render-overlay.fs
	$(SIGMA) tests/gamepad-map.fs
	$(PYTHON) tests/cpu-algebra.py --sigma $(SIGMA)
	$(PYTHON) tests/rom-sizes.py --sigma $(SIGMA)
	$(PYTHON) tests/sprite-cache.py --sigma $(SIGMA)
	$(PYTHON) tests/sprite-fetch.py --sigma $(SIGMA)
	$(PYTHON) tests/sprite-fetch-chunks.py --sigma $(SIGMA)
	$(PYTHON) tests/sprite-bus.py --sigma $(SIGMA)
	$(PYTHON) tests/sprite-integration.py --sigma $(SIGMA)
	$(PYTHON) tests/sprite-shortfall.py --sigma $(SIGMA)
	$(PYTHON) tests/audio.py --sigma $(SIGMA)
	$(PYTHON) tests/audio-tick.py --sigma $(SIGMA)
	$(PYTHON) tests/psg-mixed.py --sigma $(SIGMA)
	$(PYTHON) tests/audio-levels.py --sigma $(SIGMA)
	$(PYTHON) tests/psg-gain-cache.py --sigma $(SIGMA)
	$(PYTHON) tests/event-batching.py --sigma $(SIGMA)
	$(PYTHON) tests/scroll.py --sigma $(SIGMA)
	$(PYTHON) tests/latch-sweep.py --sigma $(SIGMA)
	$(PYTHON) tests/video-geometry.py --sigma $(SIGMA)
	$(PYTHON) tests/modes.py --sigma $(SIGMA)
	$(PYTHON) tests/mwr.py --sigma $(SIGMA)
	$(PYTHON) tests/render.py --sigma $(SIGMA)
	$(PYTHON) tests/video-erase.py --sigma $(SIGMA)
	$(PYTHON) tests/dma.py --sigma $(SIGMA)
	$(PYTHON) tests/dma-timing.py --sigma $(SIGMA)
	$(PYTHON) tests/satb.py --sigma $(SIGMA)
	$(PYTHON) tests/dma-windows.py --sigma $(SIGMA)
	$(PYTHON) tests/vram-access.py --sigma $(SIGMA)
	$(PYTHON) tests/zip-load.py --sigma $(SIGMA)
	SIGMA=$(SIGMA) $(PYTHON) tests/smoke.py

smoke:
	SIGMA=$(SIGMA) $(PYTHON) tests/smoke.py

demo:
	$(PYTHON) tools/demo.py

raster-demo:
	$(PYTHON) tools/raster_demo.py

scroll-demo:
	$(PYTHON) tools/scroll_demo.py --mode bxr
	$(PYTHON) tools/scroll_demo.py --mode byr

modes-demo:
	$(PYTHON) tools/modes_demo.py --mode bg-cg0
	$(PYTHON) tools/modes_demo.py --mode bg-cg1
	$(PYTHON) tools/modes_demo.py --mode sp-pair0
	$(PYTHON) tools/modes_demo.py --mode sp-pair1

mwr-demo:
	$(PYTHON) tools/mwr_demo.py --mode cg0-cg1
	$(PYTHON) tools/mwr_demo.py --mode cg1-cg0

dma-demo:
	$(PYTHON) tools/dma_demo.py

dma-timing-demo:
	$(PYTHON) tools/dma_timing_demo.py

satb-demo:
	$(PYTHON) tools/satb_demo.py

dma-window-demo:
	$(PYTHON) tools/dma_window_demo.py

vram-demo:
	$(PYTHON) tools/vram_demo.py --mode fast
	$(PYTHON) tools/vram_demo.py --mode slow

sprites-demo:
	$(PYTHON) tools/sprite_demo.py
	$(PYTHON) tools/sprite_demo.py --wide

audio-demo:
	$(PYTHON) tools/audio_demo.py --mode wave
	$(PYTHON) tools/audio_demo.py --mode dda
	$(PYTHON) tools/audio_demo.py --mode noise
	$(PYTHON) tools/audio_demo.py --mode lfo

play: demo
	$(SIGMA) emu/pce/play.fs build/demo.pce

# Downloads are explicit; see docs/VALIDATION.md for the pinned dataset revision.
public-test:
	$(PYTHON) tests/public.py --download --limit 2500 --sigma $(SIGMA)
