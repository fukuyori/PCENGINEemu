SIGMA ?= sigma
PYTHON ?= python3

.PHONY: test smoke demo raster-demo sprites-demo audio-demo scroll-demo play public-test benchmark

benchmark:
	$(PYTHON) tools/benchmark.py --sigma $(SIGMA)

test:
	$(SIGMA) tests/run.fs
	$(SIGMA) tests/host-audio.fs
	$(PYTHON) tests/audio.py --sigma $(SIGMA)
	$(PYTHON) tests/scroll.py --sigma $(SIGMA)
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
