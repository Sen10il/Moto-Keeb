# Host-side unit tests. No system compiler needed: uses the pip 'ziglang' package.
#   . ~/lever-switch/env.sh && make -C ~/lever-switch/esp32 test
CXX := $(or $(HOSTCXX),python -m ziglang c++)
CXXFLAGS ?= -std=c++17 -O1 -g -Wall -Wextra -Wno-unused-parameter -fsanitize=undefined
CORE := core/gesture.cpp core/bindings.cpp core/relay.cpp core/wled_cmd.cpp core/app.cpp

build/tests: test/test_main.cpp $(CORE) $(wildcard core/*.h)
	@mkdir -p build
	$(CXX) $(CXXFLAGS) -o $@ test/test_main.cpp $(CORE)

test: build/tests
	./build/tests

clean:
	rm -rf build
.PHONY: test clean
