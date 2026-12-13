SIGMA ?= sigma
PYTHON ?= python3

.PHONY: test smoke demo raster-demo sprites-demo play public-test

test:
	$(SIGMA) tests/run.fs
	SIGMA=$(SIGMA) $(PYTHON) tests/smoke.py

smoke:
	SIGMA=$(SIGMA) $(PYTHON) tests/smoke.py

demo:
	$(PYTHON) tools/demo.py

raster-demo:
	$(PYTHON) tools/raster_demo.py

sprites-demo:
	$(PYTHON) tools/sprite_demo.py
	$(PYTHON) tools/sprite_demo.py --wide

play: demo
	$(SIGMA) emu/pce/play.fs build/demo.pce

# Downloads are explicit; see docs/VALIDATION.md for the pinned dataset revision.
public-test:
	$(PYTHON) tests/public.py --download --limit 2500 --sigma $(SIGMA)
