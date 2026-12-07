;;; ===========================================================================
;;; ska_acade.lsp  -  Motor AutoLISP de la skill "planos-electricos-acade"
;;; Inserta simbolos REALES de la libreria IEC de AutoCAD Electrical (2023-2027),
;;; llena sus atributos (TAG1/TAG2, DESC1-3, MFG, CAT, LOC, INST, TERMxx...)
;;; y dibuja los cables en la capa de cables de Electrical, conectados a los
;;; puntos X?TERMnn reales de cada simbolo. Despues, las herramientas propias
;;; de Electrical (numeracion de cables, actualizacion de referencias cruzadas,
;;; reportes) trabajan sobre el dibujo como si se hubiera hecho a mano.
;;;
;;; Solo usa AutoLISP estandar (INSERT, entmake, entmod): no depende de
;;; funciones internas no documentadas de Electrical.
;;; Archivo en ASCII: los acentos van como codigos \U+XXXX de AutoCAD.
;;; ===========================================================================

(vl-load-com)

(if (null *ska-escala*)     (setq *ska-escala* 1.0))
(if (null *ska-capa-cable*) (setq *ska-capa-cable* "WIRES"))
(if (null *ska-capa-texto*) (setq *ska-capa-texto* "SKA_NOTAS"))
(setq *ska-ents* nil *ska-faltantes* nil)

;;; ------------------------------------------------------------- libreria
(defun ska:lib-ok (dir) (and dir (/= dir "") (or (findfile (strcat dir "VCR1.dwg")) (findfile (strcat dir "HCR1.dwg")))))

;;; Busca la libreria IEC: recorre ...\Documents\Autodesk\Acade*\Libs\*IEC* (cualquier version),
;;; luego la ruta de soporte de AutoCAD y, si no la encuentra, pide al usuario elegir un simbolo.
(defun ska:subdirs (dir)
  (if (vl-file-directory-p dir)
    (vl-remove-if '(lambda (x) (member x '("." ".."))) (vl-directory-files dir nil -1))))

;;; Rutas de librerias escritas en los proyectos de Electrical (*.wdp) del usuario.
;;; No depende del formato exacto del .wdp: toma cada texto con forma de ruta (C:/... o C:\...)
;;; y se queda con las carpetas que contienen VCR1.dwg o HCR1.dwg.
(defun ska:norm (d)
  (setq d (vl-string-trim " \t\"" (vl-string-translate "/" "\\" d)))
  (if (/= (substr d (strlen d)) "\\") (setq d (strcat d "\\")))
  d)

(defun ska:libs-de-wdp (ruta / f lin p d out)
  (if (setq f (open ruta "r"))
    (progn
      (while (setq lin (read-line f))
        (if (and (setq p (vl-string-search ":" lin)) (> p 0))
          (progn
            (setq d (ska:norm (substr lin p)))
            (if (and (ska:lib-ok d) (not (member (strcase d) (mapcar 'strcase out))))
              (setq out (append out (list d)))))))
      (close f)))
  out)

;;; Proyecto del dibujo: el .wdp que esta en la carpeta del dibujo (o en la carpeta superior);
;;; si no hay, el proyecto activo segun la API (c:ace_getactiveproject), si existe.
(defun ska:todos-wdp (/ docs dirs out)
  (setq docs (getvar "MYDOCUMENTSPREFIX"))
  (if (and docs (/= (substr docs (strlen docs)) "\\")) (setq docs (strcat docs "\\")))
  (foreach a (vl-remove-if-not '(lambda (x) (wcmatch (strcase x) "ACADE*")) (ska:subdirs docs))
    (setq dirs (list (strcat docs a "\\AeData\\proj\\")))
    (foreach sd (ska:subdirs (car dirs)) (setq dirs (append dirs (list (strcat docs a "\\AeData\\proj\\" sd "\\")))))
    (foreach dd dirs (foreach w (vl-directory-files dd "*.wdp" 1) (setq out (append out (list (strcat dd w)))))))
  out)
;;; El .wdp cuyo listado de dibujos incluye el dibujo actual (p. ej. E-101.dwg)
(defun ska:wdp-del-dibujo (/ nom f lin hit)
  (setq nom (strcase (getvar "DWGNAME")))
  (foreach w (ska:todos-wdp)
    (if (and (not hit) (setq f (open w "r")))
      (progn
        (while (setq lin (read-line f))
          (if (and (not hit) (vl-string-search nom (strcase lin))) (setq hit w)))
        (close f))))
  hit)
(defun ska:wdp-activo (/ r dp l)
  (setq dp (getvar "DWGPREFIX"))
  (cond
    ((and (= 1 (getvar "DWGTITLED")) (setq r (ska:wdp-del-dibujo))) r)
    ((and (= 1 (getvar "DWGTITLED")) (setq l (vl-directory-files dp "*.wdp" 1)))
     (strcat dp (car l)))
    ((and (= 1 (getvar "DWGTITLED"))
          (setq r (vl-filename-directory (vl-string-right-trim "\\" dp)))
          (setq l (vl-directory-files (strcat r "\\") "*.wdp" 1)))
     (strcat r "\\" (car l)))
    ((member (type c:ace_getactiveproject) '(SUBR USUBR EXRXSUBR))
     (setq r (vl-catch-all-apply 'c:ace_getactiveproject nil))
     (if (and (= (type r) 'STR) (findfile r)) r))))

;;; Librerias del proyecto activo (en el orden del proyecto); si no se conoce, de todos los .wdp.
(defun ska:rutas-wdp (/ docs out dirs w act)
  (if (setq act (ska:wdp-activo))
    (ska:libs-de-wdp act)
    (progn
      (setq docs (getvar "MYDOCUMENTSPREFIX"))
      (if (and docs (/= (substr docs (strlen docs)) "\\")) (setq docs (strcat docs "\\")))
      (foreach a (vl-remove-if-not '(lambda (x) (wcmatch (strcase x) "ACADE*")) (ska:subdirs docs))
        (setq dirs (list (strcat docs a "\\AeData\\proj\\")))
        (foreach sd (ska:subdirs (car dirs)) (setq dirs (append dirs (list (strcat docs a "\\AeData\\proj\\" sd "\\")))))
        (foreach dd dirs
          (foreach w (vl-directory-files dd "*.wdp" 1)
            (foreach d (ska:libs-de-wdp (strcat dd w))
              (if (not (member (strcase d) (mapcar 'strcase out))) (setq out (append out (list d))))))))
      out)))

(defun ska:preferir (lista pref)
  (append (vl-remove-if-not '(lambda (d) (wcmatch (strcase d) (strcat "*\\" (strcase pref) "\\"))) lista)
          (vl-remove-if-not '(lambda (d) (wcmatch (strcase d) "*IEC*")) lista)
          lista))

;;; Orden de busqueda: ruta recordada (SKA_LIB) -> librerias de los proyectos (.wdp) ->
;;; ...\Documents\Autodesk\Acade*\Libs -> Program Files\Libs -> ruta de soporte -> pedir al usuario.
(defun ska:buscar-lib (pref / raices cands dir found f pf act)
  (setq act (ska:wdp-activo) cands (ska:rutas-wdp))
  ;; 1) la primera libreria del proyecto activo; 2) la ruta recordada; 3) las de otros proyectos
  (if act (princ (strcat "\nProyecto: " act)))
  (if (and act cands) (setq found (car cands)))
  (if (and (not found) (ska:lib-ok (getenv "SKA_LIB"))) (setq found (getenv "SKA_LIB")))
  (if (not found)
    (foreach d (ska:preferir cands pref) (if (not found) (setq found d))))
  (setq cands nil)
  (if (not found)
    (progn
      (setq raices (list (strcat (if (getenv "PUBLIC") (getenv "PUBLIC") "C:\\Users\\Public") "\\Documents\\Autodesk\\")))
      (foreach r raices
        (foreach a (vl-sort (vl-remove-if-not '(lambda (d) (wcmatch (strcase d) "ACADE*")) (ska:subdirs r))
                            '(lambda (a b) (> (strcase a) (strcase b))))
          (foreach l (ska:subdirs (strcat r a "\\Libs\\"))
            (setq cands (append cands (list (strcat r a "\\Libs\\" l "\\")))))))
      (setq pf (if (getenv "ProgramFiles") (getenv "ProgramFiles") "C:\\Program Files"))
      (foreach l (ska:subdirs (strcat pf "\\Libs\\"))
        (setq cands (append cands (list (strcat pf "\\Libs\\" l "\\")))))
      (foreach d (ska:preferir cands pref) (if (and (not found) (ska:lib-ok d)) (setq found d)))))
  (if (and (not found) (setq f (findfile "VCR1.dwg")))
    (setq found (strcat (vl-filename-directory f) "\\")))
  (if (not found)
    (progn
      (princ "\nNo encontre la libreria IEC automaticamente.")
      (princ "\nVea la ruta en: Administrador de proyectos > Propiedades > Rutas de libreria > Librerias esquematicas.")
      (setq dir (getfiled "Seleccione cualquier simbolo de su libreria IEC (por ejemplo VCR1.dwg)" "" "dwg" 0))
      (if dir (setq found (strcat (vl-filename-directory dir) "\\")))))
  (if found (progn (setq *ska-lib* found) (setenv "SKA_LIB" found)))
  found)

;;; WD_M: bloque invisible que hace del dibujo un dibujo de AutoCAD Electrical, con los ajustes del
;;; proyecto. No se inserta desde la libreria (sus valores por defecto no son los del proyecto y dan
;;; numeros de cable "?D"): se pide al usuario que deje que Electrical lo inserte.
(defun ska:hay-wdm () (ssget "_X" '((0 . "INSERT") (2 . "WD_M"))))
(defun ska:wdm ()
  (if (ska:hay-wdm) T
    (progn
      (princ "\n*** El dibujo no tiene el bloque WD_M de AutoCAD Electrical.")
      (princ "\n    1) Guarde el dibujo y ejecute Proyecto > Actualizar/Reetiquetar todo el proyecto.")
      (princ "\n    2) En el aviso 'Special block WD_M...' deje marcada la casilla de ajustes del proyecto y pulse OK.")
      (princ "\n    3) Vuelva a ejecutar SKA_DIBUJAR.")
      nil)))

;;; Electrical solo numera las lineas que estan en una "capa de cables" (atributo WIRELAYS de WD_M,
;;; p. ej. RED*,BLK*,...). Si la capa de cables del esquema no esta en la lista, se agrega
;;; (equivale a Propiedades del dibujo > Capas > Capas de cables).
(defun ska:wdm-attr (tag / ss e d out)
  (if (setq ss (ssget "_X" '((0 . "INSERT") (2 . "WD_M"))))
    (progn
      (setq e (entnext (ssname ss 0)))
      (while (and e (= (cdr (assoc 0 (setq d (entget e)))) "ATTRIB"))
        (if (= (strcase (cdr (assoc 2 d))) tag) (setq out d))
        (setq e (entnext e)))))
  out)
;;; Modificar WIRELAYS no basta (Electrical guarda la configuracion en memoria). Por eso, si la capa
;;; pedida no coincide con WIRELAYS, se dibujan los cables en una capa que si coincide:
;;; patron "BLK*" -> "BLK_WIRES" (se prefiere BLK; si no, el primer patron de la lista).
(defun ska:patrones (v / out i)
  (while (setq i (vl-string-search "," v))
    (setq out (cons (substr v 1 i) out) v (substr v (+ i 2))))
  (reverse (if (/= v "") (cons v out) out)))
(defun ska:registrar-capa (/ d v pats p nueva)
  (if (setq d (ska:wdm-attr "WIRELAYS"))
    (progn
      (setq v (strcase (cdr (assoc 1 d))))
      (if (not (and (/= v "") (wcmatch (strcase *ska-capa-cable*) v)))
        (progn
          (setq pats (ska:patrones v)
                p (cond ((car (vl-remove-if-not '(lambda (x) (wcmatch "BLK_WIRES" x)) pats))) ((car pats))))
          (if p
            (progn
              (setq nueva (if (wcmatch "BLK_WIRES" p) "BLK_WIRES" (strcat (vl-string-right-trim "*?#" p) "_WIRES")))
              (if (wcmatch nueva p) (setq *ska-capa-cable* nueva)))
            (entmod (subst (cons 1 *ska-capa-cable*) (assoc 1 d) d)))
          (if (not (tblsearch "LAYER" *ska-capa-cable*))
            (entmake (list '(0 . "LAYER") '(100 . "AcDbSymbolTableRecord") '(100 . "AcDbLayerTableRecord")
                           (cons 2 *ska-capa-cable*) '(70 . 0) '(62 . 5))))
          (princ (strcat "\nCables en la capa '" *ska-capa-cable* "' (capa de cables del dibujo, para AEWIRENO)."))))))
  (princ))

;;; El WD_M de la libreria IEC2 antigua deja XREF_TBL* y WNUM_* = "LOCBOX" (valores corridos).
;;; Con eso Electrical numera cables "?D" y muestra tablas "?LOCBOX?". Se reponen los valores por
;;; defecto de Electrical (los mismos de IEC60617DEMO.wdp, lineas ?[69] a ?[76]).
(setq *ska-wdm-def*
  '(("XREF_TBLSTYLE" . "ACE-METRIC") ("XREF_TBLTITLE" . "%T") ("XREF_TBLINDEX" . "1,2,3,5")
    ("XREF_TBLFLDNAMS" . "W1,T1,TYPE,T2,W2,REF,SH,SHDWGNAM,FILENAME,FULLFILENAME")
    ("XREF_TBLCOLJUST" . "MC,MC,MC,MC,MC,MC,MC,MC,L,L") ("WNUM_OFFSET" . "0.0") ("WNUM_FLAGS" . "1")
    ("WNUM_GAP" . "0.000000,1.000000,0.000000")))
(defun ska:sanear-wdm (/ ss e d n tg v i)
  (setq n 0)
  (if (setq ss (ssget "_X" '((0 . "INSERT") (2 . "WD_M"))))
    (repeat (setq i (sslength ss))
      (setq e (entnext (ssname ss (setq i (1- i)))))
      (while (and e (= (cdr (assoc 0 (setq d (entget e)))) "ATTRIB"))
        (setq tg (strcase (cdr (assoc 2 d))) v (strcase (cdr (assoc 1 d))))
        (if (and (assoc tg *ska-wdm-def*) (member v '("LOCBOX" "")))
          (progn (entmod (subst (cons 1 (cdr (assoc tg *ska-wdm-def*))) (assoc 1 d) d)) (setq n (1+ n))))
        (setq e (entnext e)))))
  (if (> n 0) (princ (strcat "\nWD_M: " (itoa n) " ajustes invalidos repuestos con los valores por defecto de Electrical.")))
  n)
(defun c:SKA_CONFIG () (ska:sanear-wdm) (setq *ska-capa-cable* "WIRES") (ska:registrar-capa)
  (princ "\nListo. Ejecute AEWIRENO (y Actualizar/Reetiquetar para las referencias).") (princ))

;;; SKA_CABLES: pasa a la capa de cables valida las lineas que quedaron en "WIRES" (dibujos hechos
;;; con versiones anteriores) y muestra en que capas hay lineas. Luego ejecute AEWIRENO.
(defun c:SKA_CABLES (/ ss i d n l c)
  (setq *ska-capa-cable* "WIRES")
  (ska:registrar-capa)
  (setq n 0)
  (if (and (/= (strcase *ska-capa-cable*) "WIRES") (setq ss (ssget "_X" '((8 . "WIRES")))))
    (repeat (setq i (sslength ss))
      (setq d (entget (ssname ss (setq i (1- i)))))
      (entmod (subst (cons 8 *ska-capa-cable*) (assoc 8 d) d))
      (setq n (1+ n))))
  (princ (strcat "\nLineas movidas de WIRES a " *ska-capa-cable* ": " (itoa n)))
  (if (setq ss (ssget "_X" '((0 . "LINE"))))
    (repeat (setq i (sslength ss))
      (setq c (cdr (assoc 8 (entget (ssname ss (setq i (1- i)))))))
      (if (not (member c l)) (setq l (cons c l)))))
  (princ "\nCapas con lineas: ")
  (foreach c l (princ (strcat c " ")))
  (princ "\nAhora ejecute AEWIRENO.")
  (princ))

(defun ska:preparar (pref)
  ;; se busca en cada ejecucion: *ska-lib* queda en memoria entre cargas y podia ser de otro proyecto
  (setq *ska-lib* (ska:buscar-lib pref))
  (if (null *ska-lib*) (progn (princ "\nSin libreria: proceso cancelado.") nil)
    (progn
      (princ (strcat "\nLibreria IEC: " *ska-lib*))
      (if (not (tblsearch "LAYER" *ska-capa-cable*))
        (entmake (list '(0 . "LAYER") '(100 . "AcDbSymbolTableRecord") '(100 . "AcDbLayerTableRecord")
                       (cons 2 *ska-capa-cable*) '(70 . 0) '(62 . 5))))
      (if (not (tblsearch "LAYER" *ska-capa-texto*))
        (entmake (list '(0 . "LAYER") '(100 . "AcDbSymbolTableRecord") '(100 . "AcDbLayerTableRecord")
                       (cons 2 *ska-capa-texto*) '(70 . 0) '(62 . 7))))
      T)))

;;; Si un bloque no existe, busca uno equivalente de la misma familia en la libreria:
;;; primero NOMBRE*.dwg (p. ej. VLT1 -> VLT1G) y luego los 4 primeros caracteres (VLT1*).
(setq *ska-sustitutos* nil *ska-modo* nil)
(defun ska:existe (b) (or (tblsearch "BLOCK" b) (findfile (strcat *ska-lib* b ".dwg"))))
(defun ska:sustituto (b / l)
  (cond ((cdr (assoc b *ska-sustitutos*)))
        ((setq l (vl-directory-files *ska-lib* (strcat b "?*.dwg") 1)))
        ((setq l (vl-directory-files *ska-lib* (strcat (substr b 1 (min 4 (strlen b))) "*.dwg") 1))))
  (if (and l (listp l))
    (progn (setq l (vl-filename-base (car (vl-sort l '<))))
           (setq *ska-sustitutos* (cons (cons b l) *ska-sustitutos*))
           l)
    (cdr (assoc b *ska-sustitutos*))))
(defun ska:bloque (b / s) (if (ska:existe b) b (if (setq s (ska:sustituto b)) s b)))

;;; Comprueba los bloques; informa sustitutos y devuelve la lista de los que faltan sin reemplazo
(defun ska:verificar (bloques / falt s)
  (foreach b bloques
    (if (not (ska:existe b))
      (if (setq s (ska:sustituto b))
        (princ (strcat "\nAviso: " b " no existe; se usara " s " (misma familia)."))
        (setq falt (cons b falt)))))
  (reverse falt))

;;; ------------------------------------------------------------- insercion
(defun ska:api-p (f) (member (type f) '(SUBR USUBR EXRXSUBR)))
;;; Inserta el simbolo V (vertical) tal cual, con -INSERT. No se usa c:wd_insym2: en la prueba con
;;; AcE 2027 + IEC2 giraba los contactos hijos y el termico a horizontal. Electrical reconoce los
;;; componentes por sus atributos (TAG1/TAG2...) siempre que el dibujo tenga WD_M.
;;; xs = 1 normal, -1 espejo horizontal; rot en grados.
(defun ska:insertar-x (blk pt xs rot / f e oldreq olddia oldos oldcmd)
  (setq blk (ska:bloque blk))
  (setq f (if (tblsearch "BLOCK" blk) blk (findfile (strcat *ska-lib* blk ".dwg"))))
  (if (null f)
    (progn (setq *ska-faltantes* (cons blk *ska-faltantes*)) nil)
    (progn
      (setq oldreq (getvar "ATTREQ") olddia (getvar "ATTDIA") oldos (getvar "OSMODE") oldcmd (getvar "CMDECHO"))
      (setvar "ATTREQ" 0) (setvar "ATTDIA" 0) (setvar "OSMODE" 0) (setvar "CMDECHO" 0)
      (command "_.-INSERT" f "_non" pt (* xs *ska-escala*) *ska-escala* rot)
      (setq e (entlast))
      (setvar "ATTREQ" oldreq) (setvar "ATTDIA" olddia) (setvar "OSMODE" oldos) (setvar "CMDECHO" oldcmd)
      e)))
(defun ska:insertar (blk pt) (ska:insertar-x blk pt 1.0 0.0))

(defun ska:attr (ent tag val / e d hecho)
  (if (and (ska:api-p c:wd_modattrval)
           (not (vl-catch-all-error-p (vl-catch-all-apply 'c:wd_modattrval (list ent tag val nil)))))
    (setq hecho T))
  (setq e (entnext ent))
  (while (and e (= (cdr (assoc 0 (setq d (entget e)))) "ATTRIB"))
    (if (= (strcase (cdr (assoc 2 d))) (strcase tag))
      (progn (entmod (subst (cons 1 val) (assoc 1 d) d)) (setq hecho T)))
    (setq e (entnext e)))
  (entupd ent)
  hecho)

(defun ska:pt-attr (d)
  (if (or (/= 0 (cdr (assoc 72 d))) (/= 0 (cdr (assoc 74 d))))
    (cdr (assoc 11 d))
    (cdr (assoc 10 d))))

;;; Puntos de conexion X<dir>TERMnn; dir "2" = arriba, "8" = abajo
(defun ska:terms (ent dir / e d out)
  (setq e (entnext ent))
  (while (and e (= (cdr (assoc 0 (setq d (entget e)))) "ATTRIB"))
    (if (wcmatch (strcase (cdr (assoc 2 d))) (strcat "X" dir "TERM##"))
      (setq out (cons (ska:pt-attr d) out)))
    (setq e (entnext e)))
  (reverse out))

(defun ska:mas-cercano (pts ref / best dmin dd)
  (foreach p pts
    (setq dd (abs (- (car p) (car ref))))
    (if (or (null dmin) (< dd dmin)) (setq dmin dd best p)))
  best)

;;; Punto de conexion superior / inferior de un componente (o su insercion)
;;; Si el simbolo no tiene X2/X8, usa el punto de conexion mas alto / mas bajo que tenga.
(defun ska:todos (ent) (mapcar 'caddr (ska:conexiones ent)))
(defun ska:extremo (l mayor / best)
  (foreach p l (if (or (null best) (if mayor (> (cadr p) (cadr best)) (< (cadr p) (cadr best)))) (setq best p)))
  best)
(defun ska:term-sup (ent ref / l) (setq l (ska:terms ent "2"))
  (cond (l (ska:mas-cercano l ref)) ((setq l (ska:todos ent)) (ska:extremo l T)) (T (cdr (assoc 10 (entget ent))))))
(defun ska:term-inf (ent ref / l) (setq l (ska:terms ent "8"))
  (cond (l (ska:mas-cercano l ref)) ((setq l (ska:todos ent)) (ska:extremo l nil)) (T (cdr (assoc 10 (entget ent))))))

;;; ------------------------------------------------------------- cables
(defun ska:2d (p) (list (car p) (cadr p) 0.0))

(defun ska:linea (p1 p2)
  (setq p1 (ska:2d p1) p2 (ska:2d p2))
  (if (> (distance p1 p2) 1e-6)
    (setq *ska-puntos* (cons p1 (cons p2 *ska-puntos*))))
  (if (> (distance p1 p2) 1e-6)
    (entmake (list '(0 . "LINE") (cons 8 *ska-capa-cable*) (cons 10 p1) (cons 11 p2)))))

;;; Cable ortogonal: primero vertical desde p1, luego horizontal hasta p2
(defun ska:orto (p1 p2 / pm)
  (if (or (equal (car p1) (car p2) 1e-6) (equal (cadr p1) (cadr p2) 1e-6))
    (ska:linea p1 p2)
    (progn (setq pm (list (car p1) (cadr p2)))
           (ska:linea p1 pm) (ska:linea pm p2))))

(defun ska:ent (id) (cdr (assoc id *ska-ents*)))

;;; Une el terminal superior del componente id con el punto pt (encima)
(defun ska:une-sup (id pt / e) (if (setq e (ska:ent id)) (ska:orto (ska:term-sup e pt) pt)))
;;; Une el terminal inferior del componente id con el punto pt (debajo)
(defun ska:une-inf (id pt / e) (if (setq e (ska:ent id)) (ska:orto (ska:term-inf e pt) pt)))
;;; Une inferior de A con superior de B
(defun ska:une (a b / ea eb p1 p2)
  (setq ea (ska:ent a) eb (ska:ent b))
  (if (and ea eb)
    (progn
      (setq p1 (ska:term-inf ea (cdr (assoc 10 (entget eb))))
            p2 (ska:term-sup eb p1))
      (ska:orto p1 p2))))

;;; ------------------------------------------------------------- componentes
;;; attrs: lista de (TAG . valor)
;;; Rotulado ordenado: tag y descripciones a la izquierda del conductor (alineados a la derecha),
;;; pines horizontales a la derecha del conductor, a la altura de su punto de conexion.
(if (null *ska-txt*) (setq *ska-txt* (list 12.0 3.0 2.5)))
(if (null *ska-hpin*) (setq *ska-hpin* 2.0))
(defun ska:pon (d pares)
  (foreach pr pares
    (setq d (if (assoc (car pr) d) (subst pr (assoc (car pr) d) d) (append d (list pr)))))
  (entmod d))
;;; (71 . 0) quita el texto "al reves" que deja una insercion en espejo
(defun ska:mover-attr (d p h al)
  (ska:pon d (list (cons 10 p) (cons 11 p) (cons 40 h) (cons 50 0.0) (cons 71 0) (cons 72 al) (cons 74 2))))
(defun ska:ocultar (d) (ska:pon d (list (cons 70 (logior 1 (cdr (assoc 70 d)))))))
(defun ska:conexiones (ent / e d tg out)
  (setq e (entnext ent))
  (while (and e (= (cdr (assoc 0 (setq d (entget e)))) "ATTRIB"))
    (setq tg (strcase (cdr (assoc 2 d))))
    (if (wcmatch tg "X#TERM##")
      (setq out (cons (list (substr tg 3) (substr tg 2 1) (ska:pt-attr d)) out)))
    (setq e (entnext e)))
  out)
(defun ska:ordenar (ent / ip ax iy e d tg dx ht hd l pc cx)
  (setq ip (cdr (assoc 10 (entget ent))) l (append (ska:terms ent "2") (ska:terms ent "8"))
        ax (if l (car (car l)) (car ip)) iy (cadr ip)
        dx (car *ska-txt*) ht (cadr *ska-txt*) hd (caddr *ska-txt*) cx (ska:conexiones ent))
  (setq e (entnext ent))
  (while (and e (= (cdr (assoc 0 (setq d (entget e)))) "ATTRIB"))
    (setq tg (strcase (cdr (assoc 2 d))))
    (if (and (= 0 (logand 1 (cdr (assoc 70 d)))) (/= "" (cdr (assoc 1 d))))
      (cond
        ((member tg '("TAG1" "TAG2" "TAGSTRIP"))
         (ska:mover-attr d (list (- ax dx) (+ iy 2.0) 0.0) ht 2))
        ((wcmatch tg "DESC#")
         (ska:mover-attr d (list (- ax dx) (- iy 2.5 (* 3.5 (1- (atoi (substr tg 5))))) 0.0) hd 2))
        ((wcmatch tg "TERM##")
         (if (setq pc (assoc tg cx))
           (setq pc (list (+ ax 1.5) (if (= (cadr pc) "2") (- (cadr (caddr pc)) 2.0) (+ (cadr (caddr pc)) 2.0)) 0.0))
           (setq pc (list (+ ax 1.5) (cadr (ska:pt-attr d)) 0.0)))
         (ska:mover-attr d pc 2.0 0))))
    (setq e (entnext e)))
  (entupd ent))

(defun ska:comp (id blk pt attrs / e)
  (if (setq e (ska:insertar blk pt))
    (progn
      (foreach a attrs (ska:attr e (car a) (cdr a)))
      (ska:ordenar e)
      (setq *ska-ents* (cons (cons id e) *ska-ents*))))
  e)

(defun ska:texto (s pt h al / d)
  (entmake (list '(0 . "TEXT") (cons 8 *ska-capa-texto*) (cons 10 (ska:2d pt)) (cons 11 (ska:2d pt))
                 (cons 40 h) (cons 1 s) (cons 72 al) '(73 . 2))))

;;; ------------------------------------------------------------- modo libre
;;; Rotulado con posiciones dadas (plano fiel a una referencia). opts: lista de pares
;;;   ("tag" x y al) ("desc" x y al) ("dx" . n) ("TERMnn" x y al) ("ocultar" "TAG1" "DESC1" ...)
;;; al: 0 izquierda, 1 centro, 2 derecha. Sin "tag"/"desc": a la izquierda del simbolo, a dx mm.
(defun ska:rotular (ent opts / ip ax iy e d tg cx pc n o dx ocul dir)
  (setq ip (cdr (assoc 10 (entget ent))) ax (car ip) iy (cadr ip) cx (ska:conexiones ent)
        dx (cond ((cdr (assoc "dx" opts))) (T (car *ska-txt*))) ocul (cdr (assoc "ocultar" opts)))
  (setq e (entnext ent))
  (while (and e (= (cdr (assoc 0 (setq d (entget e)))) "ATTRIB"))
    (setq tg (strcase (cdr (assoc 2 d))))
    (if (and (= 0 (logand 1 (cdr (assoc 70 d)))) (/= "" (cdr (assoc 1 d))))
      (cond
        ((member tg ocul) (ska:ocultar d))
        ((member tg '("TAG1" "TAG2" "TAGSTRIP"))
         (if (setq o (cdr (assoc "tag" opts)))
           (ska:mover-attr d (list (car o) (cadr o) 0.0) (cadr *ska-txt*) (caddr o))
           (ska:mover-attr d (list (- ax dx) (+ iy 2.0) 0.0) (cadr *ska-txt*) 2)))
        ((wcmatch tg "DESC#")
         (setq n (1- (atoi (substr tg 5))))
         (if (setq o (cdr (assoc "desc" opts)))
           (ska:mover-attr d (list (car o) (- (cadr o) (* 3.5 n)) 0.0) (caddr *ska-txt*) (caddr o))
           (ska:mover-attr d (list (- ax dx) (- iy 2.5 (* 3.5 n)) 0.0) (caddr *ska-txt*) 2)))
        ((wcmatch tg "TERM##")
         (cond
           ((setq o (cdr (assoc tg opts))) (ska:mover-attr d (list (car o) (cadr o) 0.0) *ska-hpin* (caddr o)))
           ((setq pc (assoc tg cx))
            (setq dir (cadr pc) pc (caddr pc))
            (ska:mover-attr d (list (+ (car pc) 1.0)
                                    (cond ((= dir "2") (- (cadr pc) *ska-hpin*)) ((= dir "8") (+ (cadr pc) *ska-hpin*)) (T (+ (cadr pc) 1.5)))
                                    0.0) *ska-hpin* 0))))))
    (setq e (entnext e)))
  (entupd ent))

(defun ska:comp2 (id blk pt xs rot attrs opts / e)
  (if (setq e (ska:insertar-x blk pt xs rot))
    (progn
      (foreach a attrs (ska:attr e (car a) (cdr a)))
      (ska:rotular e opts)
      (setq *ska-ents* (cons (cons id e) *ska-ents*))))
  e)

;;; Punto real del pin n ("01") del componente id; si tiene varios (bornes), el mas cercano a ref
(defun ska:pin (id n ref / e best dmin dd)
  (if (setq e (ska:ent id))
    (foreach c (ska:conexiones e)
      (if (= (car c) (strcat "TERM" n))
        (progn
          (setq dd (distance (ska:2d (caddr c)) (ska:2d ref)))
          (if (or (null dmin) (< dd dmin)) (setq dmin dd best (caddr c)))))))
  best)

;;; Cable por puntos: cada elemento es (x y) o ("id" "nn" x y) = pin real (x y es su posicion esperada).
;;; Tramos rectos; si dos puntos no estan alineados: primero vertical y luego horizontal.
(defun ska:cable (items / pts p)
  (setq pts (mapcar '(lambda (it) (if (= (type (car it)) 'STR) (cond ((ska:pin (car it) (cadr it) (cddr it))) ((cddr it))) it)) items))
  (setq p (car pts))
  (foreach q (cdr pts) (if (and p q) (ska:orto p q)) (setq p q)))

;;; Valida que cada pin de cada componente tenga un cable que termine en el (un pin con varios puntos,
;;; como los bornes, basta con uno). *ska-libres*: pines que quedan sin conectar a proposito ("id:TERMnn").
(setq *ska-libres* nil)
(defun ska:validar (/ abiertos ok tag nums)
  (foreach par *ska-ents*
    (setq nums nil)
    (foreach c (ska:conexiones (cdr par)) (if (not (member (car c) nums)) (setq nums (cons (car c) nums))))
    (foreach n nums
      (if (not (member (strcat (car par) ":" n) *ska-libres*))
        (progn
          (setq ok nil)
          (foreach c (ska:conexiones (cdr par))
            (if (= (car c) n)
              (foreach q *ska-puntos* (if (< (distance (ska:2d (caddr c)) q) 0.5) (setq ok T)))))
          (if (not ok)
            (progn
              (setq tag (car (vl-remove nil (mapcar '(lambda (t_) (ska:valor (cdr par) t_)) '("TAG1" "TAG2" "TAGSTRIP")))))
              (setq abiertos (cons (strcat (if tag tag (car par)) " (" n ")") abiertos))))))))
  (if abiertos
    (progn (princ "\n*** Bornes sin cable: ") (foreach a (reverse abiertos) (princ (strcat a "  "))))
    (princ "\nConectividad OK: todos los bornes de los componentes tienen cable.")))
(defun ska:valor (ent tag / e d v)
  (setq e (entnext ent))
  (while (and e (= (cdr (assoc 0 (setq d (entget e)))) "ATTRIB"))
    (if (and (= (strcase (cdr (assoc 2 d))) tag) (/= "" (cdr (assoc 1 d)))) (setq v (cdr (assoc 1 d))))
    (setq e (entnext e)))
  v)

(defun ska:escala-aviso (/ d v)
  (if (and (setq d (ska:wdm-attr "FEATURE_SCL")) (setq v (atof (cdr (assoc 1 d)))) (> v 0)
           (> (abs (- v *ska-escala*)) 0.01))
    (princ (strcat "\nAVISO: el multiplicador de escala del dibujo es " (rtos v 2 2)
                   "; los numeros de cable saldran " (rtos (/ v *ska-escala*) 2 1)
                   " veces mas grandes que los simbolos. Cambielo a " (rtos *ska-escala* 2 2)
                   " en Propiedades del dibujo > Formato de dibujo > Multiplicador de escala."))))

(defun ska:fin ()
  (ska:escala-aviso)
  (ska:validar)
  (if *ska-faltantes*
    (progn
      (princ "\n*** Bloques no encontrados (no se insertaron): ")
      (foreach b *ska-faltantes* (princ (strcat b " ")))
      (princ "\nCorrija sus nombres en referencias/simbolos_iec.json y vuelva a generar.")))
  (princ "\n\nListo. Pasos siguientes en AutoCAD Electrical:")
  (princ "\n  1) Ficha Proyecto: 'Actualizar/Reetiquetar todo el proyecto': marque referencias cruzadas; NO marque reetiquetar componentes para conservar los tags del esquema.")
  (princ "\n  2) Ficha Cables: 'Insertar numeros de cable' (AEWIRENO), opcion Proyecto o Dibujo.")
  (princ "\n  3) Informes > Lista de materiales, componentes, cables, bornes...")
  (princ))
