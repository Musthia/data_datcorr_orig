@echo off
pyinstaller --noconfirm --clean --onefile --windowed ^
  --icon "img/Musthia.ico" ^
  --add-data "img;img" ^
  --add-data "ui;ui" ^
  --add-data "model;model" ^
  --hidden-import ui.plantilla_ESCRIBANIA ^
  --hidden-import ui.plantilla_IGPJ ^
  --hidden-import ui.plantilla_IGPJ_LISTADO_NUEVO ^
  --hidden-import ui.plantilla_IPS ^
  --hidden-import ui.plantilla_PEDIATRICO ^
  --hidden-import ui.plantilla_MATERNIDAD ^
  --hidden-import ui.labels_png_rc ^
  --hidden-import controller.dialogo_backups ^
  --hidden-import controller.gestionador_backups ^
  --hidden-import controller.restore_backups ^
  --hidden-import controller.dialogo_restaurar_backups ^
  --hidden-import controller.estadisticas ^
  --hidden-import controller.dialogo_estadisticas ^
  --hidden-import controller.exportador_excel ^
  --hidden-import controller.creador_plantillas ^
  --hidden-import controller.dialogo_crear_plantilla ^
  --hidden-import controller.cargador_plantillas ^
  --hidden-import controller.selector_bases ^
  --hidden-import controller.dialogo_campos_habilitados ^
  --hidden-import controller.helpers_campos ^
  --hidden-import model.datcorr_dao_escribania ^
  --hidden-import model.datcorr_dao_igpj ^
  --hidden-import model.datcorr_dao_igpj_listado_nuevo ^
  --hidden-import model.datcorr_dao_ips ^
  --hidden-import model.datcorr_dao_maternidad ^
  --hidden-import model.datcorr_dao_pediatrico ^
  --hidden-import ui.theme ^
  --hidden-import ui.styles ^
  base_datcorr.py
pause
