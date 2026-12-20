CXX ?= c++
PYTHON ?= python3
MANAGER ?= ../manager
PHONE ?= ../mobile-app
PUBLIC_KEY ?= release/SportHUD-G30.pem
PACKAGE ?= dist/SportHUD-1.0.2.nbt
HEADERS := $(wildcard src/*.hpp) src/settings.inc
FLAGS := -std=c++11 -Wall -Wextra -Werror -Isrc
OPENSSL_FLAGS ?= -lcrypto -lz

.PHONY: test check-package check-phone previews
test: build/test-bridge build/test-hud build/host-app
	@set -e; tmp=$$(mktemp -d build/test.XXXXXXXX); \
	trap 'rm -rf "$$tmp"' EXIT; \
	build/test-bridge "$$tmp"
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py'
	build/test-hud

build/test-hud: tests/test_hud.cpp renderer/hud_link.hpp src/diagnostics.hpp | build
	$(CXX) $(FLAGS) $(CXXFLAGS) -Irenderer -UNDEBUG $< $(LDFLAGS) -o $@

build:
	mkdir -p $@

build/host-app: src/main.cpp $(HEADERS) | build
	$(CXX) $(FLAGS) $(CXXFLAGS) $< $(LDFLAGS) -o $@

build/test-bridge: tests/test_bridge.cpp tests/logic_test.hpp $(HEADERS) | build
	$(CXX) $(FLAGS) $(CXXFLAGS) -UNDEBUG $< $(LDFLAGS) -o $@

build/test-package: tests/test_package.cpp $(HEADERS) $(MANAGER)/build/libnbt-verify.a | build
	$(CXX) $(FLAGS) $(CXXFLAGS) -UNDEBUG -I"$(MANAGER)/include" $< \
		"$(MANAGER)/build/libnbt-verify.a" $(LDFLAGS) $(OPENSSL_FLAGS) -o $@

check-package: build/test-package
	"$(MANAGER)/build/nbt-verify" "$(PACKAGE)" "$(PUBLIC_KEY)" sport-hud g30-2111-b28
	@set -e; tmp=$$(mktemp -d build/check.XXXXXXXX); \
	trap 'rm -rf "$$tmp"' EXIT; \
	(cd "$$tmp" && "$(CURDIR)/build/test-package" "$(abspath $(PACKAGE))" \
	    "$(abspath $(PUBLIC_KEY))" $(if $(PREVIOUS),"$(abspath $(PREVIOUS))")); \
	if test -n "$(COMPARE)"; then \
	    cmp "$$tmp/app" "$(COMPARE)/app"; \
	    cmp "$$tmp/assets/sport-hud" "$(COMPARE)/sport-hud"; \
	fi

check-phone:
	node --experimental-transform-types tests/check_phone.mjs "$(abspath $(PHONE))" \
	    "$(PUBLIC_KEY)" "$(PACKAGE)" "47df a308 cf2f 1c97"

build/preview: tests/preview.cpp renderer/render.cpp renderer/render.hpp src/telemetry.hpp build/qnx/art.hpp
	$(CXX) $(FLAGS) $(CXXFLAGS) -Irenderer -Ibuild/qnx -Ibuild/qnx/src -DNBT_CLUSTER_PROFILE_G30 \
	    tests/preview.cpp renderer/render.cpp $(LDFLAGS) -o $@

previews: build/preview
	@set -e; for pair in 0:classic 2:g-meter 3:output 4:warm-up 5:shift 7:m-view; do \
	    name=$${pair#*:}; layout=$${pair%:*}; \
	    build/preview 4650 8 6000 5000 build/$$name.ppm "$$layout" 89 92 340 424 -291; \
	    magick build/$$name.ppm -strip docs/$$name.png; \
	done
