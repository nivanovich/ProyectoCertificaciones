.PHONY: install dev lint test index ask agent clean

install:
\tpython -m pip install -U pip
\tpip install -e ".[dev]"

dev:
\tpip install -e .

lint:
\truff check .

test:
\tpytest -q

index:
\tpython -m app.cli index --input_dir data/raw --collection default

ask:
\tpython -m app.cli ask --collection default --question "¿De qué tratan estos documentos?"

agent:
\tpython -m app.cli agent --collection default --task "Resume el contenido y cita fuentes"

clean:
\trmdir /s /q storage 2>nul || exit 0
\trmdir /s /q .pytest_cache 2>nul || exit 0
\trmdir /s /q .ruff_cache 2>nul || exit 0
