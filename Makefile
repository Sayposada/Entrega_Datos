# Atajos. Requiere Python 3.10+ y `pip install -r requirements.txt`.
all:        ## pipeline completo (ECV, seguridad, geometría, ofertas, calidad, sitio)
	python -m pipeline.refresh
ofertas:    ## solo ofertas (se puede correr a diario/semanal)
	python -m pipeline.refresh --solo ofertas && python -m pipeline.refresh --solo calidad && python -m pipeline.refresh --solo sitio
seguridad:  ## solo seguridad (cuando lleguen archivos nuevos de MEData)
	python -m pipeline.refresh --solo seguridad && python -m pipeline.refresh --solo calidad && python -m pipeline.refresh --solo sitio
test:
	python -m unittest discover -s tests -v
serve:      ## ver la página en http://localhost:8000
	cd web && python -m http.server 8000
extraer:    ## leer un documento o base de una inmobiliaria: make extraer ARCHIVO=ruta.pdf OPER=arriendo
	python -m pipeline.extract_docs $(ARCHIVO) $(if $(OPER),--operacion $(OPER),)
