PORT ?= 8000

.PHONY: refresh serve test all

refresh:   ## fetch all indicators into site/data
	python3 -m pipeline

serve:     ## serve the dashboard at http://localhost:$(PORT)
	python3 -m http.server -d site $(PORT)

test:      ## offline unit tests
	python3 -m unittest discover -s tests -t . -v

all: test refresh serve
