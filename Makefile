# Use Conductor's allocated port when running inside Conductor, else 8123.
PORT ?= $(or $(CONDUCTOR_PORT),8123)
DBS := demo/earthquakes.db demo/sleep_and_gpa.db demo/aom_units.db demo/everest.db

.PHONY: dev data test install clean pypi

## dev: build demo data if needed, then run the preview server with the plugin
dev:
	@test -f demo/aom_units.db || $(MAKE) data
	uv run --with-editable . --with datasette-render-images \
		datasette $(DBS) -m demo/metadata.json --port $(PORT)

## data: (re)build the local demo SQLite databases from the public instance
data:
	uv run --with sqlite-utils demo/build.py

## test: run the plugin test suite
test:
	uv run --with-editable '.[test]' --with pytest-asyncio pytest -q

## clean: remove the generated demo databases
clean:
	rm -f $(DBS)
	
## pypi: build the distribution and publish it to PyPI
pypi:
	uv build
	uv publish

