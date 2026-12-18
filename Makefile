export TMPDIR := $(CURDIR)/.tmp
export PYTHONDONTWRITEBYTECODE := 1
export XDG_CACHE_HOME := $(TMPDIR)/cache
export CCACHE_DIR := $(TMPDIR)/ccache
export PIP_CACHE_DIR := $(TMPDIR)/pip
export ZIG_GLOBAL_CACHE_DIR := $(TMPDIR)/zigglobal
export ZIG_LOCAL_CACHE_DIR := $(TMPDIR)/ziglocal
export PLAYWRIGHT_BROWSERS_PATH := $(TMPDIR)/pw
PYTHON := .tmp/venv/bin/python
.PHONY: setup test audit
setup:
	mkdir -p .tmp/pristine
	python3 -m venv .tmp/venv
	$(PYTHON) -m pip install -r requirements.txt
.tmp/libsector.so: psx/sector.c psx/lz.c
	mkdir -p .tmp
	$(CC) -std=c11 -Wall -Wextra -Werror -O3 -shared -fPIC $^ -o $@
test: native
	$(PYTHON) -m pytest -q -o cache_dir=.tmp/pytest tests
	$(PYTHON) tracker/test_tracker.py
audit: .tmp/libsector.so
	$(PYTHON) -m psx.audit .tmp/pristine/ff7-?.bin > .tmp/audit.json
.PHONY: probe
probe: .tmp/libretro/probe.so
.tmp/libretro/probe.so: tests/retro_probe.c .tmp/libretro/libretro.h
	$(CC) -std=c11 -Wall -Wextra -Werror -O2 -shared -fPIC -I.tmp/libretro $< -o $@.building
	mv $@.building $@
.PHONY: native
native: .tmp/libsector.so
	$(PYTHON) -m psx.native
.PHONY: wasm
wasm: native
	$(PYTHON) wasm/prepare.py
	PATH="$(CURDIR)/.tmp/venv/bin:$$PATH" sh wasm/codecs.sh
	PYTHONPATH=. $(PYTHON) wasm/bundle.py

.PHONY: web test-web
web:
	$(PYTHON) -m engine.export
test-web: native
	PE_WEB=1 $(PYTHON) -m pytest -q -o cache_dir=.tmp/pytest tests/test_web.py
