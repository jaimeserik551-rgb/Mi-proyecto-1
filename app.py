import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date, datetime, timedelta, time as hora_t
import calendar
import unicodedata
import tempfile
import json
import os
import re
import csv
import copy
import hashlib
import secrets
import html as html_lib
import webbrowser
from pathlib import Path
import fitz
from PIL import Image, ImageTk


ARCHIVO = "usuarios_escolares.json"

AZUL_OSCURO = "#0f172a"
TARJETA = "#1a224a"
AZUL = "#00c2ff"
BLANCO = "#ffffff"
SUAVE = "#a3b3d6"
FONDO = "#edf1f5"
ROJO = "#c62828"
CAMPO = "#232e5c"
BOTON_SECUNDARIO = "#203060"
BORDE = "#35416e"
AMARILLO = "#FFCC00"
AMARILLO_CLARO = "#FCFBBD"
VERDE_CLARO = "#E5F5EF"
ROJO_SUAVE = "#FCEBEC"

USUARIO_DIRECTOR = "Director"
USUARIO_DOCENTE = "Docente"

CUENTAS_PERMITIDAS = {
    USUARIO_DIRECTOR.casefold(): (USUARIO_DIRECTOR, "Director"),
    USUARIO_DOCENTE.casefold(): (USUARIO_DOCENTE, "Maestro"),
}


def cargar_usuarios():
    ruta = Path(__file__).resolve().parent / ARCHIVO
    if not ruta.exists():
        return {}
    try:
        with ruta.open("r", encoding="utf-8") as archivo:
            datos = json.load(archivo)
        return datos if isinstance(datos, dict) else {}
    except (OSError, json.JSONDecodeError):
        messagebox.showerror("Error", "No se pudo leer el archivo de usuarios.")
        return {}


def guardar_usuarios():
    ruta = Path(__file__).resolve().parent / ARCHIVO
    try:
        temporal = ruta.with_suffix(".tmp")
        with temporal.open("w", encoding="utf-8") as archivo:
            json.dump(usuarios_guardados, archivo, ensure_ascii=False, indent=4)
        temporal.replace(ruta)
        return True
    except OSError as error:
        messagebox.showerror("Error al guardar usuarios", str(error))
        return False


def crear_hash(contrasena, sal=None):
    if sal is None:
        sal = secrets.token_hex(16)

    resultado = hashlib.pbkdf2_hmac(
        "sha256",
        contrasena.encode("utf-8"),
        bytes.fromhex(sal),
        200000
    )

    return sal, resultado.hex()


def verificar_contrasena(contrasena, datos):
    try:
        _, resultado = crear_hash(contrasena, datos["sal"])
        return secrets.compare_digest(resultado, datos["hash"])
    except (KeyError, TypeError, ValueError):
        return False


usuarios_guardados = cargar_usuarios()


def _buscar_cuenta(usuario):
    """Busca una cuenta sin distinguir mayúsculas y minúsculas."""
    clave = (usuario or "").strip().casefold()
    for nombre_guardado, datos in usuarios_guardados.items():
        if str(nombre_guardado).casefold() == clave:
            return nombre_guardado, datos
    return None, None


def registrar_usuario():
    """
    Configuración inicial: solo permite crear la primera cuenta del director.
    Después de crearla, esta opción desaparece del inicio de sesión.
    """
    usuario_escrito = entrada_usuario.get().strip()
    contrasena = entrada_contrasena.get()

    if _buscar_cuenta(USUARIO_DIRECTOR)[0]:
        messagebox.showerror(
            "Registro cerrado",
            "La cuenta de dirección ya existe. Solo el director puede crear docentes."
        )
        return

    if usuario_escrito.casefold() != USUARIO_DIRECTOR.casefold():
        messagebox.showwarning(
            "Usuario no válido",
            f"Para la configuración inicial escribe «{USUARIO_DIRECTOR}»."
        )
        return

    if len(contrasena) < 8:
        messagebox.showwarning(
            "Contraseña corta",
            "La contraseña debe tener al menos 8 caracteres."
        )
        return

    sal, hash_contra = crear_hash(contrasena)
    usuarios_guardados[USUARIO_DIRECTOR] = {
        "sal": sal,
        "hash": hash_contra,
        "rol": "Director"
    }

    if guardar_usuarios():
        messagebox.showinfo(
            "Cuenta creada",
            "La cuenta de dirección quedó configurada. Ya puedes iniciar sesión."
        )
        entrada_usuario.delete(0, tk.END)
        entrada_usuario.insert(0, USUARIO_DIRECTOR)
        entrada_contrasena.delete(0, tk.END)
        if "boton_crear" in globals():
            boton_crear.destroy()
    else:
        usuarios_guardados.pop(USUARIO_DIRECTOR, None)


def entrar():
    usuario_escrito = entrada_usuario.get().strip()
    contrasena = entrada_contrasena.get()

    if not usuario_escrito or not contrasena:
        messagebox.showwarning(
            "Datos incompletos",
            "Escribe tu usuario y contraseña."
        )
        return

    # La cuenta genérica anterior ya no debe permitir el acceso.
    if usuario_escrito.casefold() == USUARIO_DOCENTE.casefold():
        messagebox.showerror(
            "Cuenta deshabilitada",
            "La cuenta genérica «Docente» ya no está permitida. "
            "Solicita al director tu usuario personal."
        )
        return

    usuario, datos = _buscar_cuenta(usuario_escrito)
    if not usuario or not isinstance(datos, dict):
        messagebox.showerror(
            "Cuenta no encontrada",
            "No existe una cuenta con ese usuario. "
            "Solicita al director que te proporcione una."
        )
        return

    rol = datos.get("rol")
    if rol not in ("Director", "Maestro"):
        messagebox.showerror(
            "Acceso denegado",
            "La cuenta no tiene un rol válido."
        )
        return

    if not verificar_contrasena(contrasena, datos):
        messagebox.showerror(
            "Acceso denegado",
            "La contraseña es incorrecta."
        )
        return

    ventana.withdraw()
    abrir_panel(usuario, rol)


def desplazar_contenido_con_rueda(event, lienzo):
    try:
        if lienzo is None or not lienzo.winfo_exists():
            return
        zona = lienzo.master
        widget = lienzo.winfo_containing(event.x_root, event.y_root)
    except (tk.TclError, KeyError):
        return

    interno = None
    while widget is not None:
        if interno is None and isinstance(
            widget, (ttk.Treeview, tk.Listbox, tk.Text)
        ):
            interno = widget
        if widget is zona:
            break
        widget = widget.master
    else:
        return

    if interno is not None:
        try:
            if tuple(interno.yview()) != (0.0, 1.0):
                return
        except tk.TclError:
            pass

    if event.num == 4:
        cantidad = -1
    elif event.num == 5:
        cantidad = 1
    elif event.delta:
        cantidad = int(-event.delta / 120)
        if cantidad == 0:
            cantidad = -1 if event.delta > 0 else 1
    else:
        return
    lienzo.yview_scroll(cantidad, "units")


MESES = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
    "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
]
DIAS_SEMANA = ["Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do"]


def normalizar_texto(texto):
    texto = unicodedata.normalize("NFD", texto)
    return "".join(
        c for c in texto if unicodedata.category(c) != "Mn"
    ).casefold()


class SelectorFecha(tk.Frame):

    def __init__(
        self, parent, inicial=None, fuente=("Segoe UI", 10),
        fondo="#F8FAFC", borde="#E2E8F0", acento="#356AE6",
        acento_claro="#EAF0FF", texto="#24344D", suave="#718096",
        ipady=8
    ):
        super().__init__(
            parent, bg=fondo, highlightbackground=borde,
            highlightcolor=acento, highlightthickness=1
        )
        self.fuente = fuente
        self.fondo = fondo
        self.borde = borde
        self.acento = acento
        self.acento_claro = acento_claro
        self.texto = texto
        self.suave = suave
        self.popup = None
        self.interior = None
        self.mes = 1
        self.anio = 2000

        self.var = tk.StringVar(
            value=(inicial or date.today()).strftime("%d/%m/%Y")
        )

        self.entrada = tk.Entry(
            self, textvariable=self.var, font=fuente, bg=fondo, fg=texto,
            readonlybackground=fondo, relief="flat", bd=0,
            highlightthickness=0, state="readonly", cursor="hand2"
        )
        self.entrada.pack(
            side="left", fill="x", expand=True, padx=(10, 0), ipady=ipady
        )

        self.icono = tk.Label(
            self, text="📅", bg=fondo, fg=acento, cursor="hand2",
            font=("Segoe UI Emoji", 11)
        )
        self.icono.pack(side="right", padx=(6, 10))

        self.entrada.bind("<Button-1>", self._alternar)
        self.icono.bind("<Button-1>", self._alternar)
        self.bind("<Destroy>", self._al_destruir)

    def get(self):
        return self.var.get()

    def set(self, valor):
        if isinstance(valor, date):
            valor = valor.strftime("%d/%m/%Y")
        self.var.set(valor)

    def _fecha_actual(self):
        try:
            return datetime.strptime(self.var.get(), "%d/%m/%Y").date()
        except ValueError:
            return date.today()

    def _al_destruir(self, event):
        if event.widget is self:
            self.cerrar()

    def _alternar(self, event=None):
        if self.popup is not None:
            self.cerrar()
        else:
            self.abrir()
        return "break"

    def abrir(self):
        actual = self._fecha_actual()
        self.mes, self.anio = actual.month, actual.year

        self.popup = tk.Toplevel(self)
        self.popup.overrideredirect(True)
        self.popup.configure(bg=self.borde)
        try:
            self.popup.attributes("-topmost", True)
        except tk.TclError:
            pass

        self.interior = tk.Frame(self.popup, bg="#FFFFFF", padx=10, pady=10)
        self.interior.pack(padx=1, pady=1)
        self._construir()

        self.update_idletasks()
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height() + 2
        self.popup.geometry(f"+{x}+{y}")
        self.popup.focus_force()
        self.popup.bind("<FocusOut>", self._al_perder_foco)
        self.popup.bind("<Escape>", lambda e: self.cerrar())

    def _al_perder_foco(self, event=None):
        self.after(120, self._revisar_foco)

    def _revisar_foco(self):
        try:
            if self.popup is not None and self.popup.focus_displayof() is None:
                self.cerrar()
        except tk.TclError:
            self.popup = None

    def cerrar(self):
        if self.popup is not None:
            try:
                self.popup.destroy()
            except tk.TclError:
                pass
        self.popup = None
        self.interior = None

    def _cambiar_mes(self, delta):
        mes = self.mes + delta
        if mes < 1:
            mes, self.anio = 12, self.anio - 1
        elif mes > 12:
            mes, self.anio = 1, self.anio + 1
        self.mes = mes
        self._construir()

    def _elegir(self, fecha):
        self.var.set(fecha.strftime("%d/%m/%Y"))
        self.cerrar()

    def _construir(self):
        if self.interior is None:
            return
        for w in self.interior.winfo_children():
            w.destroy()

        def boton_flecha(texto, delta):
            return tk.Button(
                cabecera, text=texto, command=lambda: self._cambiar_mes(delta),
                bg="#FFFFFF", fg=self.texto, activebackground=self.acento_claro,
                activeforeground=self.acento, relief="flat", bd=0,
                cursor="hand2", font=("Segoe UI", 12, "bold"), width=3
            )

        cabecera = tk.Frame(self.interior, bg="#FFFFFF")
        cabecera.pack(fill="x", pady=(0, 8))
        boton_flecha("‹", -1).pack(side="left")
        boton_flecha("›", 1).pack(side="right")
        tk.Label(
            cabecera, text=f"{MESES[self.mes - 1]} {self.anio}",
            bg="#FFFFFF", fg=self.texto, font=("Segoe UI", 10, "bold")
        ).pack(side="left", expand=True)

        cuadro = tk.Frame(self.interior, bg="#FFFFFF")
        cuadro.pack()

        for i, d in enumerate(DIAS_SEMANA):
            tk.Label(
                cuadro, text=d, bg="#FFFFFF", fg=self.suave,
                font=("Segoe UI", 8, "bold"), width=4, pady=4
            ).grid(row=0, column=i)

        seleccionada = self._fecha_actual()
        hoy = date.today()

        for fila, semana in enumerate(
            calendar.monthcalendar(self.anio, self.mes), start=1
        ):
            for col, dia in enumerate(semana):
                if dia == 0:
                    continue
                f = date(self.anio, self.mes, dia)
                if f == seleccionada:
                    bg, fg = self.acento, "#FFFFFF"
                elif f == hoy:
                    bg, fg = self.acento_claro, self.acento
                else:
                    bg, fg = "#FFFFFF", self.texto
                tk.Button(
                    cuadro, text=str(dia), width=3,
                    command=lambda d=f: self._elegir(d),
                    bg=bg, fg=fg, activebackground=self.acento,
                    activeforeground="#FFFFFF", relief="flat", bd=0,
                    cursor="hand2", font=("Segoe UI", 9), pady=4
                ).grid(row=fila, column=col, padx=1, pady=1)

        tk.Button(
            self.interior, text="Hoy", command=lambda: self._elegir(date.today()),
            bg=self.acento_claro, fg=self.acento, activebackground=self.acento,
            activeforeground="#FFFFFF", relief="flat", bd=0, cursor="hand2",
            font=("Segoe UI", 9, "bold"), pady=6
        ).pack(fill="x", pady=(8, 0))


class BuscadorAlumno(tk.Frame):

    def __init__(
        self, parent, nombres, fuente=("Segoe UI", 10),
        fondo="#F8FAFC", borde="#E2E8F0", acento="#356AE6",
        acento_claro="#EAF0FF", texto="#24344D", suave="#718096",
        ipady=8, placeholder="Buscar alumno por nombre..."
    ):
        super().__init__(
            parent, bg=fondo, highlightbackground=borde,
            highlightcolor=acento, highlightthickness=1
        )
        self.nombres = list(nombres)
        self.fuente = fuente
        self.fondo = fondo
        self.borde = borde
        self.acento = acento
        self.acento_claro = acento_claro
        self.texto = texto
        self.suave = suave
        self.placeholder = placeholder
        self.placeholder_activo = False
        self.popup = None
        self.lista = None
        self.visibles = []

        self.var = tk.StringVar()
        self.entrada = tk.Entry(
            self, textvariable=self.var, font=fuente, bg=fondo, fg=texto,
            insertbackground=texto, relief="flat", bd=0, highlightthickness=0
        )
        self.entrada.pack(
            side="left", fill="x", expand=True, padx=(10, 0), ipady=ipady
        )

        tk.Label(
            self, text="🔍", bg=fondo, fg=suave, font=("Segoe UI Emoji", 10)
        ).pack(side="right", padx=(6, 10))

        self.entrada.bind("<FocusIn>", self._al_enfocar)
        self.entrada.bind("<FocusOut>", self._al_perder_foco)
        self.entrada.bind("<KeyRelease>", self._al_teclear)
        self.entrada.bind("<Down>", lambda e: self._mover(1))
        self.entrada.bind("<Up>", lambda e: self._mover(-1))
        self.entrada.bind("<Return>", self._confirmar)
        self.entrada.bind("<Escape>", lambda e: self._cerrar_popup())
        self.bind("<Destroy>", self._al_destruir)

        self._poner_placeholder()

    def get(self):
        texto = "" if self.placeholder_activo else self.var.get().strip()
        for nombre in self.nombres:
            if nombre.casefold() == texto.casefold():
                return nombre
        return texto

    def set(self, valor):
        self._cerrar_popup()
        if valor:
            self.var.set(valor)
            self.placeholder_activo = False
            self.entrada.config(fg=self.texto)
        else:
            self.var.set("")
            self.placeholder_activo = False
            self.entrada.config(fg=self.texto)
            if self.focus_get() is not self.entrada:
                self._poner_placeholder()

    def _poner_placeholder(self):
        if not self.var.get():
            self.var.set(self.placeholder)
            self.entrada.config(fg=self.suave)
            self.placeholder_activo = True

    def _al_enfocar(self, event=None):
        if self.placeholder_activo:
            self.var.set("")
            self.entrada.config(fg=self.texto)
            self.placeholder_activo = False
        self.config(highlightbackground=self.acento)
        self._filtrar()

    def _al_perder_foco(self, event=None):
        self.after(150, self._finalizar)

    def _finalizar(self):
        try:
            self._cerrar_popup()
            self.config(highlightbackground=self.borde)
            self._poner_placeholder()
        except tk.TclError:
            pass

    def _al_destruir(self, event):
        if event.widget is self:
            self._cerrar_popup()

    def _al_teclear(self, event):
        if event.keysym in (
            "Down", "Up", "Return", "KP_Enter", "Escape", "Tab",
            "Left", "Right", "Home", "End", "Shift_L", "Shift_R",
            "Control_L", "Control_R"
        ):
            return
        self._filtrar()

    def _filtrar(self):
        consulta = []
        if not self.placeholder_activo:
            consulta = normalizar_texto(self.var.get()).split()
        self.visibles = [
            n for n in self.nombres
            if all(p in normalizar_texto(n) for p in consulta)
        ]
        self._mostrar_popup()

    def _mostrar_popup(self):
        if self.popup is None:
            self.popup = tk.Toplevel(self)
            self.popup.overrideredirect(True)
            self.popup.configure(bg=self.borde)
            try:
                self.popup.attributes("-topmost", True)
            except tk.TclError:
                pass
            self.lista = tk.Listbox(
                self.popup, font=self.fuente, bg="#FFFFFF", fg=self.texto,
                selectbackground=self.acento, selectforeground="#FFFFFF",
                relief="flat", bd=0, highlightthickness=0,
                activestyle="none", exportselection=False, cursor="hand2"
            )
            self.lista.pack(padx=1, pady=1, fill="both", expand=True)
            self.lista.bind("<ButtonPress-1>", self._clic_lista)
            self.lista.bind("<Motion>", self._mover_raton)

        self.lista.delete(0, "end")
        if self.visibles:
            for nombre in self.visibles:
                self.lista.insert("end", "  " + nombre)
            self.lista.selection_set(0)
            self.lista.config(fg=self.texto)
        else:
            self.lista.insert("end", "  Sin resultados")
            self.lista.config(fg=self.suave)

        self.lista.config(height=min(max(len(self.visibles), 1), 6))
        self.update_idletasks()
        self.popup.update_idletasks()
        ancho = self.winfo_width()
        alto = self.lista.winfo_reqheight() + 2
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height() + 2
        self.popup.geometry(f"{ancho}x{alto}+{x}+{y}")

    def _cerrar_popup(self):
        if self.popup is not None:
            try:
                self.popup.destroy()
            except tk.TclError:
                pass
        self.popup = None
        self.lista = None

    def _seleccionar(self, nombre):
        self.var.set(nombre)
        self.placeholder_activo = False
        self.entrada.config(fg=self.texto)
        self._cerrar_popup()
        self.entrada.icursor("end")

    def _clic_lista(self, event):
        indice = self.lista.nearest(event.y)
        if 0 <= indice < len(self.visibles):
            self._seleccionar(self.visibles[indice])
        return "break"

    def _mover_raton(self, event):
        if not self.visibles:
            return
        indice = self.lista.nearest(event.y)
        self.lista.selection_clear(0, "end")
        self.lista.selection_set(indice)

    def _mover(self, delta):
        if self.popup is None:
            self._filtrar()
            return "break"
        if not self.visibles:
            return "break"
        actual = self.lista.curselection()
        indice = (actual[0] if actual else -1) + delta
        indice = max(0, min(len(self.visibles) - 1, indice))
        self.lista.selection_clear(0, "end")
        self.lista.selection_set(indice)
        self.lista.see(indice)
        return "break"

    def _confirmar(self, event=None):
        if self.popup is not None and self.visibles:
            actual = self.lista.curselection()
            self._seleccionar(self.visibles[actual[0] if actual else 0])
        return "break"


def buscar_pdf(idioma="espanol"):
    base = Path(__file__).resolve().parent
    nombre = (
        "diccionario_ingles.pdf" if idioma == "ingles"
        else "diccionario_espanol.pdf"
    )
    for carpeta in (base, base.parent, Path.cwd()):
        ruta = carpeta / nombre
        if ruta.exists():
            return ruta
    return None


class VisorPDF(tk.Frame):

    def __init__(
        self, parent, fondo="#F3F6FB", tarjeta="#FFFFFF", borde="#E1E8F0",
        acento="#3478F6", acento_oscuro="#2359C4", acento_claro="#E8F0FF",
        texto="#172B4D", suave="#718096", idioma="espanol"
    ):
        super().__init__(parent, bg=fondo)
        self.fondo, self.tarjeta, self.borde = fondo, tarjeta, borde
        self.acento, self.acento_oscuro = acento, acento_oscuro
        self.acento_claro, self.texto, self.suave = acento_claro, texto, suave
        self.zoom = 1.1
        self.ruta = None
        self.imagenes = []

        barra = tk.Frame(self, bg=fondo)
        barra.pack(fill="x", pady=(0, 10))

        self.info = tk.Label(
            barra, text="", bg=fondo, fg=suave, font=("Arial", 9, "bold")
        )
        self.info.pack(side="left")

        def boton(texto_b, comando, claro=False):
            return tk.Button(
                barra, text=texto_b, command=comando,
                bg=acento_claro if claro else acento,
                fg=acento_oscuro if claro else "#FFFFFF",
                activebackground=acento_oscuro, activeforeground="#FFFFFF",
                font=("Arial", 9, "bold"), relief="flat", bd=0,
                cursor="hand2", padx=12, pady=6
            )

        boton("＋", lambda: self.cambiar_zoom(0.15)).pack(side="right", padx=(0, 8))
        boton("－", lambda: self.cambiar_zoom(-0.15)).pack(side="right", padx=(0, 8))

        self.paginas = tk.Frame(self, bg=fondo)
        self.paginas.pack(fill="x")

        self.idioma = idioma
        ruta_pdf = buscar_pdf(idioma)
        if ruta_pdf:
            self.cargar(str(ruta_pdf))
        else:
            self._mensaje(
                "No se encontró «diccionario.pdf».\n"
                "Pulsa «Elegir otro PDF» para buscarlo."
            )

    def _mensaje(self, texto):
        for w in self.paginas.winfo_children():
            w.destroy()
        self.imagenes.clear()
        tk.Label(
            self.paginas, text=texto, bg=self.tarjeta, fg=self.suave,
            font=("Arial", 10), highlightbackground=self.borde,
            highlightthickness=1, pady=30
        ).pack(fill="x")

    def elegir_pdf(self):
        ruta = filedialog.askopenfilename(
            title="Selecciona el diccionario en PDF",
            filetypes=[("Archivos PDF", "*.pdf")]
        )
        if ruta:
            self.cargar(ruta)

    def cargar(self, ruta):
        self.ruta = ruta
        self._dibujar()

    def cambiar_zoom(self, delta):
        self.zoom = max(0.5, min(2.5, self.zoom + delta))
        if self.ruta:
            self._dibujar()

    def abrir_externo(self):
        if not self.ruta:
            messagebox.showwarning("Sin PDF", "Todavía no hay un PDF cargado.")
            return
        try:
            if hasattr(os, "startfile"):
                os.startfile(self.ruta)
            else:
                webbrowser.open(Path(self.ruta).as_uri())
        except OSError as error:
            messagebox.showerror("Error", f"No se pudo abrir el PDF:\n{error}")

    def _dibujar(self):
        for w in self.paginas.winfo_children():
            w.destroy()
        self.imagenes.clear()
        try:
            with fitz.open(self.ruta) as doc:
                total = len(doc)
                matriz = fitz.Matrix(self.zoom, self.zoom)
                for numero, pagina in enumerate(doc, start=1):
                    pix = pagina.get_pixmap(matrix=matriz, alpha=False)
                    img = Image.frombytes(
                        "RGB", (pix.width, pix.height), pix.samples
                    )
                    foto = ImageTk.PhotoImage(img)
                    self.imagenes.append(foto)

                    marco = tk.Frame(
                        self.paginas, bg=self.tarjeta,
                        highlightbackground=self.borde, highlightthickness=1
                    )
                    marco.pack(pady=8)
                    tk.Label(marco, image=foto, bg=self.tarjeta, bd=0).pack()
                    tk.Label(
                        marco, text=f"Página {numero} de {total}",
                        bg=self.tarjeta, fg=self.suave, font=("Arial", 8)
                    ).pack(pady=(2, 6))
            self.info.config(
                text=f"{Path(self.ruta).name}  ·  {total} páginas  ·  "
                     f"Zoom {int(self.zoom * 100)}%"
            )
        except Exception as error:
            self.info.config(text="")
            self._mensaje(f"No se pudo abrir el PDF:\n{error}")


ARCHIVO_DATOS = "datos_escolares.json"
UMBRAL_ALERTA = 3
TIPOS_INCIDENCIA = ["Conducta", "Académico", "Incidente", "Otro"]
DIAS_ABREV = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]


def _datos_vacios():
    return {
        "grupos": {},
        "docentes": [],
        "asistencias": {},
        "justificantes": [],
        "incidencias": [],
        "cartas": [],
        "historial": [],
        "notificadas": [],
        "director": {}
    }


def cargar_datos():
    ruta = Path(__file__).resolve().parent / ARCHIVO_DATOS
    datos = _datos_vacios()
    if not ruta.exists():
        return datos
    try:
        with ruta.open("r", encoding="utf-8") as archivo:
            guardados = json.load(archivo)
        if isinstance(guardados, dict):
            datos.update(guardados)
        return datos
    except (OSError, json.JSONDecodeError):
        messagebox.showerror("Error", "No se pudieron leer los datos escolares.")
        return datos


DATOS = cargar_datos()


def guardar_datos():
    ruta = Path(__file__).resolve().parent / ARCHIVO_DATOS
    try:
        temporal = ruta.with_suffix(".tmp")
        with temporal.open("w", encoding="utf-8") as archivo:
            json.dump(DATOS, archivo, ensure_ascii=False, indent=4)
        temporal.replace(ruta)
        return True
    except OSError as error:
        messagebox.showerror("Error al guardar", str(error))
        return False


def parse_fecha(texto):
    try:
        return datetime.strptime(texto, "%d/%m/%Y").date()
    except (ValueError, TypeError):
        return None


def hoy_texto():
    return date.today().strftime("%d/%m/%Y")


def todos_alumnos():
    nombres = {a for lista in DATOS["grupos"].values() for a in lista}
    return sorted(nombres, key=normalizar_texto)


def grupo_de(alumno):
    for grupo, lista in DATOS["grupos"].items():
        if alumno in lista:
            return grupo
    return ""


def buscar_docente(usuario):
    if not usuario:
        return None
    u = normalizar_texto(usuario.strip())
    for d in DATOS["docentes"]:
        if u in (
            normalizar_texto(str(d.get("usuario", ""))),
            normalizar_texto(str(d.get("nombre", "")))
        ):
            return d
    return None


def conteo_alumno(alumno):
    asistio = retardos = faltas = 0
    ultima = None
    for fecha, registros in DATOS["asistencias"].items():
        estado = registros.get(alumno)
        if estado == "Asistió":
            asistio += 1
        elif estado in ("Retardo", "Faltó"):
            if estado == "Retardo":
                retardos += 1
            else:
                faltas += 1
            f = parse_fecha(fecha)
            if f and (ultima is None or f > ultima):
                ultima = f
    return asistio, retardos, faltas, ultima


def faltas_acumuladas(alumno):
    _, retardos, faltas, _ = conteo_alumno(alumno)
    return retardos + faltas


def alumnos_en_alerta(alumnos=None):
    nombres = alumnos if alumnos is not None else todos_alumnos()
    resultado = []
    for nombre in nombres:
        _, retardos, faltas, ultima = conteo_alumno(nombre)
        if retardos + faltas >= UMBRAL_ALERTA:
            resultado.append({
                "alumno": nombre,
                "grupo": grupo_de(nombre),
                "faltas": faltas,
                "retardos": retardos,
                "total": retardos + faltas,
                "ultima": ultima.strftime("%d/%m/%Y") if ultima else ""
            })
    return sorted(resultado, key=lambda a: -a["total"])


def resumen_alumnos():
    filas = []
    for grupo in sorted(DATOS["grupos"]):
        for nombre in DATOS["grupos"][grupo]:
            asistio, retardos, faltas, _ = conteo_alumno(nombre)
            filas.append({
                "grupo": grupo, "alumno": nombre, "asistio": asistio,
                "retardo": retardos, "falto": faltas,
                "total": retardos + faltas
            })
    return filas


def registrar_historial(tipo, detalle, grupo, quien):
    DATOS["historial"].append({
        "fecha": hoy_texto(), "tipo": tipo, "detalle": detalle,
        "grupo": grupo or "—", "quien": quien or "—"
    })
    guardar_datos()


def registrar_historial_unico(tipo, detalle, grupo, quien):
    for h in DATOS["historial"]:
        if (
            h.get("fecha") == hoy_texto() and h.get("tipo") == tipo
            and h.get("detalle") == detalle
        ):
            return
    registrar_historial(tipo, detalle, grupo, quien)


def revisar_alerta(alumno, quien):
    total = faltas_acumuladas(alumno)
    notificadas = DATOS["notificadas"]
    if total >= UMBRAL_ALERTA and alumno not in notificadas:
        notificadas.append(alumno)
        registrar_historial(
            "Alerta",
            f"Alerta de inasistencias · {alumno} ({total} faltas)",
            grupo_de(alumno), quien
        )
        messagebox.showwarning(
            "Alerta de inasistencias",
            f"{alumno} acumula {total} faltas "
            "(los retardos cuentan como falta).\n\n"
            "Se activó una alerta. Puedes consultarla e imprimirla "
            "en la sección Alertas."
        )
    elif total < UMBRAL_ALERTA and alumno in notificadas:
        notificadas.remove(alumno)
        guardar_datos()


def guardar_justificante(alumno, fecha, tipo, motivo, quien):
    reg = {
        "alumno": alumno, "grupo": grupo_de(alumno), "fecha": fecha,
        "tipo": tipo, "motivo": motivo, "registro": quien
    }
    DATOS["justificantes"].append(reg)
    registrar_historial("Justificante", f"Justificante de {alumno}", reg["grupo"], quien)
    return reg


def guardar_incidencia(alumno, fecha, tipo, prioridad, motivo, quien):
    reg = {
        "alumno": alumno, "grupo": grupo_de(alumno), "fecha": fecha,
        "tipo": tipo, "prioridad": prioridad, "motivo": motivo,
        "registro": quien
    }
    DATOS["incidencias"].append(reg)
    registrar_historial(
        "Incidencia", f"Incidencia de {tipo.lower()} · {alumno}",
        reg["grupo"], quien
    )
    return reg


def asistencia_hoy_conteos():
    alumnos = todos_alumnos()
    registros = DATOS["asistencias"].get(hoy_texto(), {})
    estados = [registros.get(a, "") for a in alumnos]
    p = estados.count("Asistió")
    r = estados.count("Retardo")
    f = estados.count("Faltó")
    return p, r, f, len(alumnos) - p - r - f, len(alumnos)


def estado_hoy_partes():
    p, r, f, pend, _ = asistencia_hoy_conteos()
    return [
        ("Asistieron", p, "#16A34A"),
        ("Retardos", r, "#CA8A04"),
        ("Faltas", f, "#E11D48"),
        ("Sin registrar", pend, "#94A3B8")
    ]


def pct_por_grupo():
    hoy = date.today()
    resultado = []
    for grupo in sorted(DATOS["grupos"]):
        total = presentes = 0
        for fecha, registros in DATOS["asistencias"].items():
            f = parse_fecha(fecha)
            if not f or (f.year, f.month) != (hoy.year, hoy.month):
                continue
            for alumno in DATOS["grupos"][grupo]:
                estado = registros.get(alumno)
                if estado:
                    total += 1
                    if estado == "Asistió":
                        presentes += 1
        if total:
            resultado.append((grupo, round(100 * presentes / total)))
    return resultado


def pct_semana():
    fechas = sorted(
        (parse_fecha(f), f) for f in DATOS["asistencias"] if parse_fecha(f)
    )
    resultado = []
    for f, texto in fechas[-5:]:
        estados = [e for e in DATOS["asistencias"][texto].values() if e]
        if estados:
            resultado.append((
                f"{DIAS_ABREV[f.weekday()]} {f.day:02d}",
                round(100 * estados.count("Asistió") / len(estados))
            ))
    return resultado


def incidencias_por_tipo():
    return [
        (tipo, sum(1 for i in DATOS["incidencias"] if i.get("tipo") == tipo))
        for tipo in TIPOS_INCIDENCIA
    ]


ESTILO_IMPRESION = (
    "<style>"
    "body{font-family:Arial,Helvetica,sans-serif;color:#172B4D;margin:30px;}"
    "h1{font-size:20px;margin:0;}"
    "h2{font-size:16px;margin:16px 0 2px;}"
    ".sub{color:#555;font-size:12px;margin:0 0 16px;}"
    "table{border-collapse:collapse;width:100%;font-size:12px;}"
    "th{background:#EDF2F8;text-align:left;}"
    "th,td{border:1px solid #cfd8e3;padding:6px 8px;vertical-align:top;}"
    ".campo{margin:6px 0;font-size:14px;}"
    ".texto{margin:6px 0 0;font-size:14px;white-space:pre-wrap;"
    "border:1px solid #cfd8e3;padding:10px;min-height:70px;}"
    ".firmas{display:flex;gap:40px;margin-top:80px;}"
    ".firma{flex:1;border-top:1px solid #000;text-align:center;"
    "padding-top:6px;font-size:12px;}"
    "@media print{@page{margin:14mm;}}"
    "</style>"
)


def _esc(valor):
    return html_lib.escape("" if valor is None else str(valor))


def _encabezado_doc(titulo, subtitulo=""):
    partes = [subtitulo] if subtitulo else []
    partes.append("Impreso el " + hoy_texto())
    return (
        "<h1>PRIMARIA NEZAHUALCÓYOTL</h1><h2>" + _esc(titulo) + "</h2>"
        "<div class='sub'>" + _esc("  ·  ".join(partes)) + "</div>"
    )


def imprimir_html(titulo, cuerpo):
    documento = (
        "<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'><title>"
        + _esc(titulo) + "</title>" + ESTILO_IMPRESION + "</head><body>"
        + cuerpo
        + "<script>window.onload=function(){setTimeout(function(){"
        "window.print();},300);};</script></body></html>"
    )
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".html",
            prefix="impresion_", delete=False
        ) as archivo:
            archivo.write(documento)
            ruta = archivo.name
        webbrowser.open(Path(ruta).as_uri())
    except OSError as error:
        messagebox.showerror(
            "No se pudo imprimir", f"No fue posible preparar la impresión.\n\n{error}"
        )


def imprimir_tabla(titulo, subtitulo, columnas, filas):
    if not filas:
        messagebox.showinfo("Sin registros", "No hay registros para imprimir.")
        return
    cabecera = "".join(f"<th>{_esc(c)}</th>" for c in columnas)
    cuerpo = "".join(
        "<tr>" + "".join(f"<td>{_esc(v)}</td>" for v in fila) + "</tr>"
        for fila in filas
    )
    imprimir_html(
        titulo,
        _encabezado_doc(titulo, subtitulo)
        + f"<table><tr>{cabecera}</tr>{cuerpo}</table>"
        + f"<div class='sub' style='margin-top:10px'>Total: {len(filas)} registro(s)</div>"
    )


def imprimir_documento(titulo, campos, etiqueta_texto, texto, firmas):
    cuerpo = _encabezado_doc(titulo)
    for nombre, valor in campos:
        cuerpo += f"<div class='campo'><b>{_esc(nombre)}:</b> {_esc(valor or '—')}</div>"
    if texto is not None:
        cuerpo += f"<h2>{_esc(etiqueta_texto)}</h2><div class='texto'>{_esc(texto)}</div>"
    cuerpo += "<div class='firmas'>" + "".join(
        f"<div class='firma'>{_esc(f)}</div>" for f in firmas
    ) + "</div>"
    imprimir_html(titulo, cuerpo)


def imprimir_justificante(reg):
    imprimir_documento(
        "Justificante de inasistencia",
        [
            ("Alumno", reg.get("alumno")), ("Grupo", reg.get("grupo")),
            ("Fecha de la ausencia", reg.get("fecha")),
            ("Tipo de justificante", reg.get("tipo")),
            ("Registrado por", reg.get("registro"))
        ],
        "Motivo", reg.get("motivo", ""),
        ["Firma del padre, madre o tutor", "Firma del docente", "Sello y firma de la dirección"]
    )


def imprimir_incidencia(reg):
    imprimir_documento(
        "Reporte de incidencia",
        [
            ("Alumno", reg.get("alumno")), ("Grupo", reg.get("grupo")),
            ("Fecha", reg.get("fecha")), ("Tipo", reg.get("tipo")),
            ("Prioridad", reg.get("prioridad")),
            ("Registrado por", reg.get("registro"))
        ],
        "Descripción", reg.get("motivo", ""),
        ["Firma del padre, madre o tutor", "Firma del docente", "Sello y firma de la dirección"]
    )


def imprimir_alerta(alerta):
    imprimir_documento(
        "Alerta de inasistencias",
        [
            ("Alumno", alerta.get("alumno")), ("Grupo", alerta.get("grupo")),
            ("Faltas", alerta.get("faltas")), ("Retardos", alerta.get("retardos")),
            ("Total de faltas acumuladas", alerta.get("total")),
            ("Última fecha", alerta.get("ultima"))
        ],
        "Observaciones",
        f"El alumno alcanzó el límite de {UMBRAL_ALERTA} faltas acumuladas "
        "(un retardo cuenta como falta). Se solicita dar seguimiento con el "
        "padre, madre o tutor.",
        ["Firma del padre, madre o tutor", "Firma del docente", "Sello y firma de la dirección"]
    )


def imprimir_alertas(alertas, grupo=""):
    imprimir_tabla(
        "Alertas de inasistencias",
        f"Grupo {grupo}" if grupo else "Todos los grupos",
        ["Grupo", "Alumno", "Faltas", "Retardos", "Total de faltas", "Última fecha"],
        [
            (a["grupo"] or "—", a["alumno"], a["faltas"], a["retardos"],
             a["total"], a["ultima"] or "—")
            for a in alertas
        ]
    )


def imprimir_registros(tipo, grupo=None):
    if tipo == "justificantes":
        registros, titulo = DATOS["justificantes"], "Justificantes registrados"
        columnas = ["Fecha", "Alumno", "Grupo", "Tipo", "Motivo", "Registró"]
        campos = ("fecha", "alumno", "grupo", "tipo", "motivo", "registro")
    else:
        registros, titulo = DATOS["incidencias"], "Incidencias registradas"
        columnas = ["Fecha", "Alumno", "Grupo", "Tipo", "Prioridad", "Descripción", "Registró"]
        campos = ("fecha", "alumno", "grupo", "tipo", "prioridad", "motivo", "registro")
    if grupo in DATOS["grupos"]:
        registros = [r for r in registros if r.get("grupo") == grupo]
    imprimir_tabla(
        titulo, f"Grupo {grupo}" if grupo in DATOS["grupos"] else "Todos los grupos",
        columnas, [tuple(r.get(c, "") for c in campos) for r in registros]
    )


def imprimir_docentes():
    imprimir_tabla(
        "Directorio docente", "",
        ["N.º empleado", "Docente", "Puesto", "Grupo", "Entrada", "Salida", "Teléfono"],
        [
            (d.get("numero"), d.get("nombre"), d.get("puesto"), d.get("grado"),
             d.get("entrada"), d.get("salida"), d.get("telefono"))
            for d in DATOS["docentes"]
        ]
    )


def _falta_openpyxl():
    messagebox.showerror(
        "Falta una librería",
        "Para usar Excel instala openpyxl:\n\npip install openpyxl"
    )


def exportar_excel(columnas, filas, titulo):
    try:
        from openpyxl import Workbook
    except ImportError:
        _falta_openpyxl()
        return False
    if not filas:
        messagebox.showinfo("Sin registros", "No hay registros para exportar.")
        return False
    ruta = filedialog.asksaveasfilename(
        title="Exportar a Excel", defaultextension=".xlsx",
        filetypes=[("Libro de Excel", "*.xlsx")],
        initialfile=normalizar_texto(titulo).replace(" ", "_") + ".xlsx"
    )
    if not ruta:
        return False
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Datos"
    hoja.append(list(columnas))
    for fila in filas:
        hoja.append(list(fila))
    try:
        libro.save(ruta)
    except OSError as error:
        messagebox.showerror("Error al guardar", f"No se pudo guardar el archivo:\n{error}")
        return False
    messagebox.showinfo("Exportado", "El archivo de Excel se guardó correctamente.")
    return True


COLUMNAS_PLANTILLA = {
    "alumnos": ["Nombre", "Grupo"],
    "docentes": [
        "Nombre", "Grupo", "Puesto", "Entrada", "Salida", "Teléfono",
        "Nombre del contacto", "Teléfono de emergencia", "Relación del contacto",
        "Afiliación médica", "Fecha de ingreso", "Usuario", "Número de empleado"
    ]
}

COLUMNAS_TEXTO_PLANTILLA = {
    "Entrada", "Salida", "Teléfono", "Teléfono de emergencia",
    "Usuario", "Número de empleado"
}

ENCABEZADOS_CONOCIDOS = {
    "nombre", "alumno", "nombre del alumno", "nombre completo", "nombres",
    "nombre s", "apellido paterno", "apellido materno", "grupo", "grado",
    "grado y grupo", "docente", "maestro", "puesto", "cargo", "entrada",
    "hora de entrada", "salida", "hora de salida", "telefono", "celular",
    "nombre del contacto", "telefono de emergencia", "emergencia",
    "relacion del contacto", "relacion", "contacto", "afiliacion medica",
    "seguro", "fecha de ingreso", "ingreso", "usuario", "numero de empleado",
    "numero", "no de empleado", "n empleado", "numero empleado"
}

NOMBRES_HOJA_GENERICOS = re.compile(
    r"(hoja|sheet|libro|alumnos|alumno|datos|docentes|docente|plantilla|lista)\d*"
)


def descargar_plantilla(tipo):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        _falta_openpyxl()
        return
    ruta = filedialog.asksaveasfilename(
        title="Guardar plantilla de Excel", defaultextension=".xlsx",
        filetypes=[("Libro de Excel", "*.xlsx")],
        initialfile=f"plantilla_{tipo}.xlsx"
    )
    if not ruta:
        return
    libro = Workbook()
    hoja = libro.active
    hoja.title = tipo.capitalize()
    columnas = COLUMNAS_PLANTILLA[tipo]
    hoja.append(columnas)
    for indice, titulo in enumerate(columnas, start=1):
        celda = hoja.cell(row=1, column=indice)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="2563EB")
        celda.alignment = Alignment(horizontal="center", vertical="center")
        letra = celda.column_letter
        hoja.column_dimensions[letra].width = max(18, len(titulo) + 6)
        if titulo in COLUMNAS_TEXTO_PLANTILLA:
            for fila in range(2, 502):
                hoja.cell(row=fila, column=indice).number_format = "@"
    hoja.freeze_panes = "A2"
    try:
        libro.save(ruta)
        messagebox.showinfo(
            "Plantilla guardada",
            "Llena la plantilla (una fila por persona) y cárgala con "
            "«Carga masiva (Excel)»."
        )
    except OSError as error:
        messagebox.showerror("Error al guardar", f"No se pudo guardar la plantilla:\n{error}")


def _normalizar_encabezado(valor):
    texto = normalizar_texto(str(valor if valor is not None else ""))
    return re.sub(r"[^a-z0-9]+", " ", texto).strip()


def _valor_a_texto(valor):
    if valor is None:
        return ""
    if isinstance(valor, datetime):
        if valor.year < 1901:
            return valor.strftime("%H:%M")
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, hora_t):
        return valor.strftime("%H:%M")
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if isinstance(valor, float):
        if valor.is_integer():
            return str(int(valor))
        return str(valor)
    return " ".join(str(valor).split())


def _hojas_del_archivo(ruta):
    sufijo = Path(ruta).suffix.lower()
    if sufijo == ".csv":
        for codificacion in ("utf-8-sig", "cp1252"):
            try:
                with open(ruta, "r", encoding=codificacion, newline="") as archivo:
                    muestra = archivo.read(4096)
                    archivo.seek(0)
                    try:
                        dialecto = csv.Sniffer().sniff(muestra, delimiters=",;\t")
                    except csv.Error:
                        dialecto = csv.excel
                    filas = [tuple(f) for f in csv.reader(archivo, dialecto)]
                return [("", filas)]
            except UnicodeDecodeError:
                continue
        raise ValueError("No se pudo leer la codificación del archivo CSV.")
    if sufijo == ".xls":
        raise ValueError(
            "El formato .xls antiguo no es compatible.\n\n"
            "Abre el archivo en Excel y guárdalo como «Libro de Excel (.xlsx)»."
        )
    from openpyxl import load_workbook
    libro = load_workbook(ruta, data_only=True)
    try:
        return [
            (hoja.title, [tuple(f) for f in hoja.iter_rows(values_only=True)])
            for hoja in libro.worksheets
            if hoja.sheet_state == "visible"
        ]
    finally:
        libro.close()


def _localizar_encabezado(filas):
    for indice, fila in enumerate(filas[:20]):
        encabezados = [_normalizar_encabezado(c) for c in fila]
        if any(e in ENCABEZADOS_CONOCIDOS for e in encabezados):
            return indice
    return None


def _leer_filas_excel(ruta):
    try:
        hojas = _hojas_del_archivo(ruta)
    except ImportError:
        _falta_openpyxl()
        return None
    except ValueError as error:
        messagebox.showerror("Formato no compatible", str(error))
        return None
    except Exception as error:
        messagebox.showerror("Error", f"No se pudo leer el archivo:\n{error}")
        return None

    resultado = []
    for titulo, filas in hojas:
        posicion = _localizar_encabezado(filas)
        if posicion is None:
            continue
        encabezados = [_normalizar_encabezado(c) for c in filas[posicion]]
        for numero, fila in enumerate(filas[posicion + 1:], start=posicion + 2):
            if not any(c is not None and str(c).strip() for c in fila):
                continue
            registro = {"_hoja": titulo, "_fila": numero}
            for i, encabezado in enumerate(encabezados):
                if not encabezado or i >= len(fila) or encabezado in registro:
                    continue
                registro[encabezado] = _valor_a_texto(fila[i])
            resultado.append(registro)

    if not resultado:
        messagebox.showwarning(
            "Archivo sin datos",
            "No se encontraron filas con datos.\n\n"
            "La primera fila debe tener los encabezados de la plantilla "
            "(por ejemplo «Nombre» y «Grupo») y las siguientes los registros."
        )
        return None
    return resultado


def _campo(registro, *nombres):
    for nombre in nombres:
        valor = registro.get(nombre)
        if valor:
            return " ".join(valor.split())
    return ""


def _clave(texto):
    return re.sub(r"[^a-z0-9]", "", normalizar_texto(texto or ""))


def _nombre_grupo(texto):
    return " ".join((texto or "").split()).upper()


def _resolver_grupo(texto):
    nombre = _nombre_grupo(texto)
    clave = _clave(nombre)
    for existente in DATOS["grupos"]:
        if _clave(existente) == clave:
            return existente
    return nombre


def _grupo_desde_hoja(titulo):
    clave = _clave(titulo)
    if not clave or NOMBRES_HOJA_GENERICOS.fullmatch(clave):
        return ""
    return titulo


def _normalizar_hora(texto):
    texto = (texto or "").strip()
    if not texto:
        return ""
    try:
        numero = float(texto.replace(",", "."))
        if 0 <= numero < 1:
            minutos = round(numero * 24 * 60)
            return f"{minutos // 60 % 24:02d}:{minutos % 60:02d}"
        if numero.is_integer() and 0 <= numero <= 23:
            return f"{int(numero):02d}:00"
    except ValueError:
        pass
    limpio = texto.casefold().replace(" ", "")
    coincidencia = re.fullmatch(
        r"(\d{1,2})[:.](\d{2})(?::\d{2})?(a\.?m\.?|p\.?m\.?|hrs?\.?|h)?", limpio
    )
    if not coincidencia:
        return texto
    horas = int(coincidencia.group(1))
    minutos = int(coincidencia.group(2))
    sufijo = coincidencia.group(3) or ""
    if sufijo.startswith("p") and horas < 12:
        horas += 12
    if sufijo.startswith("a") and horas == 12:
        horas = 0
    if horas > 23 or minutos > 59:
        return texto
    return f"{horas:02d}:{minutos:02d}"


def _hora_valida(texto):
    try:
        datetime.strptime(texto, "%H:%M")
        return True
    except ValueError:
        return False


def _normalizar_fecha(texto):
    texto = (texto or "").strip()
    if not texto:
        return ""
    for formato in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y", "%d.%m.%Y"):
        try:
            return datetime.strptime(texto, formato).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return None


def _telefono_valido(texto):
    return len(re.sub(r"\D", "", texto)) >= 7


class _Incidencias:

    def __init__(self, limite=8):
        self.limite = limite
        self.lineas = []
        self.total = 0

    def anotar(self, texto):
        self.total += 1
        if len(self.lineas) < self.limite:
            self.lineas.append(texto)

    def texto(self):
        if not self.total:
            return []
        lineas = ["", "Detalle:"] + ["•  " + t for t in self.lineas]
        if self.total > len(self.lineas):
            lineas.append(f"…y {self.total - len(self.lineas)} más.")
        return lineas


def _elegir_archivo_excel(titulo):
    return filedialog.askopenfilename(
        title=titulo,
        filetypes=[
            ("Excel o CSV", "*.xlsx *.xlsm *.csv"),
            ("Libro de Excel", "*.xlsx *.xlsm"),
            ("CSV", "*.csv"),
            ("Todos los archivos", "*.*")
        ]
    )


def importar_alumnos_excel():
    ruta = _elegir_archivo_excel("Selecciona el Excel con los alumnos")
    if not ruta:
        return 0
    filas = _leer_filas_excel(ruta)
    if filas is None:
        return 0

    respaldo = copy.deepcopy(DATOS["grupos"])
    historial_previo = len(DATOS["historial"])
    ubicacion = {}
    for grupo_existente, lista in DATOS["grupos"].items():
        for alumno_existente in lista:
            ubicacion.setdefault(
                normalizar_texto(" ".join(alumno_existente.split())),
                grupo_existente
            )

    problemas = _Incidencias()
    agregados = duplicados = invalidos = conflictos = grupos_nuevos = 0

    for fila in filas:
        numero = fila.get("_fila", "?")
        base = _campo(
            fila, "nombre", "alumno", "nombre del alumno",
            "nombre completo", "nombres", "nombre s"
        )
        apellidos = " ".join(filter(None, [
            _campo(fila, "apellido paterno"), _campo(fila, "apellido materno")
        ]))
        if apellidos and normalizar_texto(apellidos) not in normalizar_texto(base):
            nombre = " ".join(filter(None, [base, apellidos]))
        else:
            nombre = base

        grupo_texto = _campo(fila, "grupo", "grado", "grado y grupo") or \
            _grupo_desde_hoja(fila.get("_hoja", ""))

        if not nombre or not grupo_texto:
            invalidos += 1
            problemas.anotar(
                f"Fila {numero}: falta "
                f"{'el nombre' if not nombre else 'el grupo'}"
            )
            continue

        grupo = _resolver_grupo(grupo_texto)
        if len(grupo) > 30:
            invalidos += 1
            problemas.anotar(f"Fila {numero}: el grupo «{grupo_texto}» no es válido")
            continue

        clave_nombre = normalizar_texto(nombre)
        destino = ubicacion.get(clave_nombre)
        if destino is not None:
            if _clave(destino) == _clave(grupo):
                duplicados += 1
            else:
                conflictos += 1
                problemas.anotar(
                    f"Fila {numero}: {nombre} ya está registrado en el grupo {destino}"
                )
            continue

        if grupo not in DATOS["grupos"]:
            DATOS["grupos"][grupo] = []
            grupos_nuevos += 1
        DATOS["grupos"][grupo].append(nombre)
        ubicacion[clave_nombre] = grupo
        agregados += 1

    if agregados or grupos_nuevos:
        DATOS["historial"].append({
            "fecha": hoy_texto(), "tipo": "Carga masiva",
            "detalle": f"Carga masiva de alumnos · {agregados} agregados",
            "grupo": "—", "quien": "Dirección"
        })
        if not guardar_datos():
            DATOS["grupos"].clear()
            DATOS["grupos"].update(respaldo)
            del DATOS["historial"][historial_previo:]
            return 0

    resumen = [
        f"Alumnos agregados: {agregados}",
        f"Grupos nuevos creados: {grupos_nuevos}",
        f"Ya existían en el grupo: {duplicados}",
        f"Nombre repetido en otro grupo: {conflictos}",
        f"Filas sin nombre o sin grupo: {invalidos}"
    ] + problemas.texto() + [
        "",
        "Columnas esperadas: Nombre y Grupo."
    ]
    messagebox.showinfo("Carga masiva de alumnos", "\n".join(resumen))
    return agregados + grupos_nuevos


def importar_docentes_excel():
    ruta = _elegir_archivo_excel("Selecciona el Excel con los docentes")
    if not ruta:
        return 0
    filas = _leer_filas_excel(ruta)
    if filas is None:
        return 0

    lista = DATOS["docentes"]
    respaldo_docentes = copy.deepcopy(lista)
    respaldo_grupos = copy.deepcopy(DATOS["grupos"])
    historial_previo = len(DATOS["historial"])

    problemas = _Incidencias()
    agregados = actualizados = invalidos = grupos_nuevos = 0
    conflictos_grupo = conflictos_usuario = conflictos_numero = 0

    for fila in filas:
        numero_fila = fila.get("_fila", "?")
        nombre = _campo(fila, "nombre", "docente", "maestro", "nombre completo")
        if not nombre:
            invalidos += 1
            problemas.anotar(f"Fila {numero_fila}: falta el nombre")
            continue

        existente = next(
            (
                d for d in lista
                if normalizar_texto(str(d.get("nombre", "")))
                == normalizar_texto(nombre)
            ),
            None
        )
        otros = [d for d in lista if d is not existente]

        grado = ""
        grado_texto = _campo(fila, "grupo", "grado", "grado y grupo")
        if grado_texto:
            candidato = _resolver_grupo(grado_texto)
            ocupado = next((d for d in otros if d.get("grado") == candidato), None)
            if len(candidato) > 30:
                invalidos += 1
                problemas.anotar(f"Fila {numero_fila}: el grupo «{grado_texto}» no es válido")
            elif ocupado is not None:
                conflictos_grupo += 1
                problemas.anotar(
                    f"Fila {numero_fila}: el grupo {candidato} ya está asignado a "
                    f"{ocupado.get('nombre', 'otro docente')}"
                )
            else:
                if candidato not in DATOS["grupos"]:
                    DATOS["grupos"][candidato] = []
                    grupos_nuevos += 1
                grado = candidato

        usuario_cuenta = _campo(fila, "usuario")
        if usuario_cuenta and any(
            normalizar_texto(str(d.get("usuario", "")))
            == normalizar_texto(usuario_cuenta)
            for d in otros
        ):
            conflictos_usuario += 1
            problemas.anotar(
                f"Fila {numero_fila}: el usuario «{usuario_cuenta}» ya está enlazado a otro docente"
            )
            usuario_cuenta = ""

        numero_empleado = _campo(
            fila, "numero de empleado", "numero", "no de empleado",
            "n empleado", "numero empleado"
        )
        if numero_empleado and numero_empleado in {
            str(d.get("numero", "")) for d in otros
        }:
            conflictos_numero += 1
            problemas.anotar(
                f"Fila {numero_fila}: el número {numero_empleado} ya pertenece a otro docente"
            )
            numero_empleado = ""

        entrada_h = _normalizar_hora(_campo(fila, "entrada", "hora de entrada"))
        salida_h = _normalizar_hora(_campo(fila, "salida", "hora de salida"))
        for etiqueta_h, valor_h in (("entrada", entrada_h), ("salida", salida_h)):
            if valor_h and not _hora_valida(valor_h):
                problemas.anotar(
                    f"Fila {numero_fila}: hora de {etiqueta_h} no válida «{valor_h}»"
                )
                if etiqueta_h == "entrada":
                    entrada_h = ""
                else:
                    salida_h = ""

        telefono = _campo(fila, "telefono", "celular")
        if telefono and not _telefono_valido(telefono):
            problemas.anotar(f"Fila {numero_fila}: teléfono no válido «{telefono}»")
            telefono = ""

        tel_emergencia = _campo(fila, "telefono de emergencia", "emergencia")
        if tel_emergencia and not _telefono_valido(tel_emergencia):
            problemas.anotar(
                f"Fila {numero_fila}: teléfono de emergencia no válido «{tel_emergencia}»"
            )
            tel_emergencia = ""

        ingreso = _campo(fila, "fecha de ingreso", "ingreso")
        if ingreso:
            ingreso_normal = _normalizar_fecha(ingreso)
            if ingreso_normal is None:
                problemas.anotar(
                    f"Fila {numero_fila}: fecha de ingreso no válida «{ingreso}»"
                )
                ingreso = ""
            else:
                ingreso = ingreso_normal

        campos = {
            "numero": numero_empleado,
            "nombre": nombre,
            "puesto": _campo(fila, "puesto", "cargo"),
            "grado": grado,
            "entrada": entrada_h,
            "salida": salida_h,
            "telefono": telefono,
            "contacto_nombre": _campo(fila, "nombre del contacto"),
            "emergencia": tel_emergencia,
            "contacto": _campo(fila, "relacion del contacto", "relacion", "contacto"),
            "seguro": _campo(fila, "afiliacion medica", "seguro"),
            "ingreso": ingreso,
            "usuario": usuario_cuenta
        }

        if existente is not None:
            existente.update({k: v for k, v in campos.items() if v})
            actualizados += 1
            continue

        if not campos["numero"]:
            usados = {str(d.get("numero", "")) for d in lista}
            n = len(lista) + 1
            while f"EMP-{n:03d}" in usados:
                n += 1
            campos["numero"] = f"EMP-{n:03d}"

        registro = {k: (v or "—") for k, v in campos.items()}
        registro["puesto"] = campos["puesto"] or "Docente de primaria"
        registro["estado"] = "En servicio"
        lista.append(registro)
        agregados += 1

    if agregados or actualizados or grupos_nuevos:
        DATOS["historial"].append({
            "fecha": hoy_texto(), "tipo": "Carga masiva",
            "detalle": (
                f"Carga masiva de docentes · {agregados} agregados, "
                f"{actualizados} actualizados"
            ),
            "grupo": "—", "quien": "Dirección"
        })
        if not guardar_datos():
            lista[:] = respaldo_docentes
            DATOS["grupos"].clear()
            DATOS["grupos"].update(respaldo_grupos)
            del DATOS["historial"][historial_previo:]
            return 0

    resumen = [
        f"Docentes agregados: {agregados}",
        f"Docentes actualizados: {actualizados}",
        f"Grupos nuevos creados: {grupos_nuevos}",
        f"Filas sin nombre o con datos no válidos: {invalidos}",
        f"Grupos ya asignados a otro docente: {conflictos_grupo}",
        f"Usuarios repetidos: {conflictos_usuario}",
        f"Números de empleado repetidos: {conflictos_numero}"
    ] + problemas.texto() + [
        "",
        "Tip: la columna «Usuario» enlaza al docente con su cuenta de inicio "
        f"de sesión. Para entrar con la cuenta «{USUARIO_DOCENTE}», escribe "
        f"{USUARIO_DOCENTE} en esa columna."
    ]
    messagebox.showinfo("Carga masiva de docentes", "\n".join(resumen))
    return agregados + actualizados + grupos_nuevos


MOTIVOS_CARTA = [
    "Inasistencias frecuentes",
    "Retardos reiterados",
    "Incidencia de convivencia / conducta",
    "Situación de salud o seguimiento especial",
]

COMPROMISOS_FAMILIA = [
    "Favorecer la puntualidad y asistencia regular del alumno/a, notificando "
    "oportunamente a la escuela (mediante los canales establecidos) cuando "
    "existan motivos de salud, traslado u otra eventualidad.",
    "Dar seguimiento en casa a las indicaciones, tareas o apoyos acordados "
    "con el docente para que el alumno/a no pierda continuidad en sus clases.",
    "Mantener comunicación respetuosa y constante con el docente y, en su "
    "caso, con la dirección escolar.",
]

COMPROMISOS_ESCUELA = [
    "Registrar y dar seguimiento oportuno a la asistencia y evolución del alumno/a.",
    "Orientar a la familia sobre las medidas de apoyo académico o de atención "
    "escolar que correspondan dentro de las posibilidades institucionales.",
]


def separar_grado_grupo(grupo):
    m = re.match(r"\s*(\d+)\s*[°ºo\-]?\s*(.*)", grupo or "")
    if m:
        return m.group(1), m.group(2).strip().upper()
    return grupo or "", ""


def texto_carta(lugar, fecha, tutor, alumno, grupo, motivos_marcados, observaciones):
    grado, letra = separar_grado_grupo(grupo)
    lineas = [
        "CARTA COMPROMISO DE ACOMPAÑAMIENTO ESCOLAR",
        "Escuela Primaria Nezahualcóyotl — Seguimiento de Asistencia y Bienestar Escolar",
        "",
        f"Lugar y fecha: {lugar}, {fecha}",
        "",
        f"Quien suscribe, C. {tutor}, en mi carácter de madre / padre / tutor/a "
        f"del alumno/a {alumno}, cursante del {grado} grado, grupo {letra}, "
        "reconozco haber sido informado(a) sobre la situación detectada en el "
        "seguimiento escolar relacionada con:",
        "",
    ]
    for motivo in MOTIVOS_CARTA:
        lineas.append(f"[{'X' if motivo in motivos_marcados else ' '}] {motivo}")
    if observaciones:
        lineas += ["", "Observaciones: " + observaciones]
    lineas += ["", "Compromisos de la familia / tutor(a):", ""]
    lineas += [f"{i}. {t}" for i, t in enumerate(COMPROMISOS_FAMILIA, 1)]
    lineas += ["", "Compromisos de la escuela / seguimiento:", ""]
    lineas += [f"{i}. {t}" for i, t in enumerate(COMPROMISOS_ESCUELA, 1)]
    lineas += [
        "",
        "Leído el presente documento y de común acuerdo, firmamos de conformidad:",
        "", "",
        "______________________________          ______________________________",
        "Nombre y firma de madre, padre o tutor/a    Nombre y firma del docente / autoridad escolar",
    ]
    return "\n".join(lineas)


def html_carta(lugar, fecha, tutor, alumno, grupo, motivos_marcados, observaciones):
    grado, letra = separar_grado_grupo(grupo)

    def sub(valor, ancho="160px"):
        return (f"<span style='display:inline-block;min-width:{ancho};"
                f"border-bottom:1px solid #000;text-align:center'>{_esc(valor)}</span>")

    casillas = "".join(
        f"<div>[{'X' if m in motivos_marcados else '&nbsp;&nbsp;'}] {_esc(m)}</div>"
        for m in MOTIVOS_CARTA
    )
    fam = "".join(f"<li>{_esc(t)}</li>" for t in COMPROMISOS_FAMILIA)
    esc = "".join(f"<li>{_esc(t)}</li>" for t in COMPROMISOS_ESCUELA)
    obs = (f"<p><b>Observaciones:</b> {_esc(observaciones)}</p>"
           if observaciones else "")
    return (
        "<div style='font-family:Arial,sans-serif;font-size:14px;line-height:1.7;"
        "max-width:780px;margin:auto'>"
        "<h2 style='text-align:center;margin:0;font-size:20px'>"
        "CARTA COMPROMISO DE ACOMPAÑAMIENTO ESCOLAR</h2>"
        "<p style='text-align:center;font-style:italic;margin:4px 0 22px'>"
        "Escuela Primaria Nezahualcóyotl — Seguimiento de Asistencia y Bienestar Escolar</p>"
        f"<p>Lugar y fecha: {sub(lugar + ', ' + fecha, '260px')}</p>"
        f"<p style='text-align:justify'>Quien suscribe, C. {sub(tutor, '300px')}, "
        f"en mi carácter de madre / padre / tutor/a del alumno/a {sub(alumno, '300px')}, "
        f"cursante del {sub(grado, '40px')} grado, grupo {sub(letra, '40px')}, "
        "reconozco haber sido informado(a) sobre la situación detectada en el "
        "seguimiento escolar relacionada con:</p>"
        f"{casillas}{obs}"
        "<p style='margin-top:22px'>Compromisos de la familia / tutor(a):</p>"
        f"<ol style='padding-left:40px'>{fam}</ol>"
        "<p>Compromisos de la escuela / seguimiento:</p>"
        f"<ol style='padding-left:40px'>{esc}</ol>"
        "<p style='margin-top:22px'>Leído el presente documento y de común acuerdo, "
        "firmamos de conformidad:</p>"
        "<div style='display:flex;gap:40px;margin-top:70px'>"
        "<div style='flex:1;border-top:1px solid #000;padding-top:6px;font-size:13px'>"
        "Nombre y firma de madre, padre o tutor/a</div>"
        "<div style='flex:1;border-top:1px solid #000;padding-top:6px;font-size:13px'>"
        "Nombre y firma del docente / autoridad escolar</div></div></div>"
    )


def abrir_panel_director(root):
    LATERAL = "#0F243E"
    SEL = "#1E3A5F"
    FONDO = "#F1F5F9"
    BLANCO = "#FFFFFF"
    BORDE = "#E2E8F0"
    TEXTO = "#0F172A"
    SUAVE = "#64748B"
    AZUL = "#2563EB"

    DOC_LATERAL = "#10243E"
    DOC_LATERAL_CLARO = "#1C3555"
    DOC_AZUL = "#3478F6"
    DOC_AZUL_OSCURO = "#2359C4"
    DOC_AZUL_CLARO = "#E8F0FF"
    DOC_FONDO = "#F3F6FB"
    DOC_BLANCO = "#FFFFFF"
    DOC_TEXTO = "#172B4D"
    DOC_GRIS = "#718096"
    DOC_BORDE = "#E1E8F0"
    DOC_VERDE = "#15966A"
    DOC_VERDE_CLARO = "#E0F7ED"

    DIRECTOR = {
        "nombre": "Director",
        "puesto": "Director del plantel",
        "numero": "—",
        "estado": "En servicio",
        "correo": "—",
        "telefono": "—",
        "plantel": "Primaria Nezahualcoyotl",
        "area": "Dirección escolar",
        "ingreso": "—"
    }
    DIRECTOR.update(DATOS.get("director", {}))

    ALUMNOS = []
    GRUPOS = []
    GRUPOS_ALUMNOS = DATOS["grupos"]
    DOCENTES = DATOS["docentes"]

    root.title("Plantel Educativo - Primaria Nezahualcoyotl")
    root.geometry("1150x680")
    root.minsize(620, 430)
    root.resizable(True, True)
    root.configure(bg=FONDO)
    root.state("zoomed")

    style = ttk.Style()
    style.theme_use("clam")

    style.configure(
        "Treeview",
        rowheight=34,
        font=("Arial", 10),
        background=BLANCO,
        fieldbackground=BLANCO,
        borderwidth=0,
        foreground=TEXTO
    )

    style.configure(
        "Treeview.Heading",
        font=("Arial", 9, "bold"),
        background="#F8FAFC",
        foreground=SUAVE
    )

    style.configure(
        "TCombobox",
        fieldbackground=BLANCO,
        background=BLANCO,
        foreground=DOC_TEXTO,
        padding=7
    )

    style.map("TCombobox", fieldbackground=[("readonly", BLANCO)])

    def crear_app():
        for widget in root.winfo_children():
            widget.destroy()

        sidebar = tk.Frame(root, bg=LATERAL, width=250)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        def ajustar_ancho_director(event=None):
            ancho_ventana = root.winfo_width()
            sidebar.config(width=180 if ancho_ventana < 700 else (210 if ancho_ventana < 900 else 250))

        root.bind("<Configure>", ajustar_ancho_director, add="+")

        main = tk.Frame(root, bg=FONDO)
        main.pack(side="left", fill="both", expand=True)

        header = tk.Frame(
            main, bg=BLANCO, height=50,
            highlightbackground=BORDE, highlightthickness=1
        )
        header.pack(fill="x")
        header.pack_propagate(False)

        body = tk.Frame(main, bg=FONDO)
        body.pack(fill="both", expand=True)

        lienzo_activo = None

        def desplazar_rueda(event):
            desplazar_contenido_con_rueda(event, lienzo_activo)
            return "break"

        def desplazar_linux_arriba(event):
            desplazar_contenido_con_rueda(event, lienzo_activo)
            return "break"

        def desplazar_linux_abajo(event):
            desplazar_contenido_con_rueda(event, lienzo_activo)
            return "break"

        root.bind_all("<MouseWheel>", desplazar_rueda)
        root.bind_all("<Button-4>", desplazar_linux_arriba)
        root.bind_all("<Button-5>", desplazar_linux_abajo)

        def limpiar_body(titulo):
            nonlocal lienzo_activo
            lienzo_activo = None
            ALUMNOS[:] = todos_alumnos()
            GRUPOS[:] = sorted(GRUPOS_ALUMNOS)

            for widget in body.winfo_children():
                widget.destroy()

            for widget in header.winfo_children():
                widget.destroy()

            tk.Label(
                header, text=titulo, font=("Arial", 13, "bold"),
                bg=BLANCO, fg=TEXTO
            ).pack(side="left", padx=20, pady=12)


        def crear_area_desplazable(parent, fondo=FONDO):
            nonlocal lienzo_activo

            zona = tk.Frame(parent, bg=fondo)
            zona.pack(fill="both", expand=True)

            lienzo = tk.Canvas(
                zona, bg=fondo, highlightthickness=0, borderwidth=0
            )
            barra = ttk.Scrollbar(
                zona, orient="vertical", command=lienzo.yview
            )
            lienzo.configure(yscrollcommand=barra.set)
            barra.pack(side="right", fill="y")
            lienzo.pack(side="left", fill="both", expand=True)

            contenido = tk.Frame(lienzo, bg=fondo)
            ventana_canvas = lienzo.create_window(
                (0, 0), window=contenido, anchor="nw"
            )

            estado_barra = {"visible": True, "pendiente": False}

            def revisar_barra():
                estado_barra["pendiente"] = False
                try:
                    if not lienzo.winfo_exists():
                        return
                    necesita = (
                        contenido.winfo_reqheight() > lienzo.winfo_height() > 1
                    )
                except tk.TclError:
                    return
                if necesita and not estado_barra["visible"]:
                    barra.pack(side="right", fill="y", before=lienzo)
                    estado_barra["visible"] = True
                elif not necesita and estado_barra["visible"]:
                    barra.pack_forget()
                    estado_barra["visible"] = False

            def actualizar_region(event=None):
                lienzo.configure(scrollregion=lienzo.bbox("all"))
                if not estado_barra["pendiente"]:
                    estado_barra["pendiente"] = True
                    lienzo.after_idle(revisar_barra)

            def ajustar_lienzo(event):
                lienzo.itemconfigure(ventana_canvas, width=event.width)
                actualizar_region()

            contenido.bind("<Configure>", actualizar_region)
            lienzo.bind("<Configure>", ajustar_lienzo)

            lienzo_activo = lienzo
            return lienzo, contenido

        def obtener_iniciales(nombre):
            palabras = nombre.split()
            return "".join(p[0] for p in palabras[:2]).upper()

        def crear_dato(parent, nombre, valor, fila, columna):
            bloque = tk.Frame(parent, bg=DOC_BLANCO)
            bloque.grid(
                row=fila, column=columna, sticky="nsew",
                padx=10, pady=9
            )

            tk.Label(
                bloque, text=nombre.upper(), bg=DOC_BLANCO,
                fg=DOC_GRIS, font=("Arial", 8, "bold"), anchor="w"
            ).pack(anchor="w")

            tk.Label(
                bloque, text=valor, bg=DOC_BLANCO,
                fg=DOC_TEXTO, font=("Arial", 10, "bold"),
                wraplength=300, justify="left", anchor="w"
            ).pack(anchor="w", pady=(5, 0))

        def crear_seccion(parent, titulo, subtitulo):
            tarjeta = tk.Frame(
                parent, bg=DOC_BLANCO,
                highlightbackground=DOC_BORDE, highlightthickness=1
            )
            tarjeta.pack(fill="x", padx=18, pady=(0, 13))

            tk.Label(
                tarjeta, text=titulo, bg=DOC_BLANCO,
                fg=DOC_TEXTO, font=("Arial", 12, "bold")
            ).pack(anchor="w", padx=16, pady=(13, 2))

            tk.Label(
                tarjeta, text=subtitulo, bg=DOC_BLANCO,
                fg=DOC_GRIS, font=("Arial", 9),
                wraplength=650, justify="left"
            ).pack(anchor="w", padx=16, pady=(0, 10))

            tk.Frame(tarjeta, bg=DOC_BORDE, height=1).pack(
                fill="x", padx=15
            )

            cuerpo = tk.Frame(tarjeta, bg=DOC_BLANCO)
            cuerpo.pack(fill="x", padx=5, pady=5)
            cuerpo.grid_columnconfigure(0, weight=1)
            cuerpo.grid_columnconfigure(1, weight=1)
            return cuerpo

        def crear_boton_docente(parent, texto, comando):
            return tk.Button(
                parent, text=texto, command=comando,
                bg=DOC_AZUL, fg=DOC_BLANCO,
                activebackground=DOC_AZUL_OSCURO,
                activeforeground=DOC_BLANCO,
                font=("Arial", 8, "bold"), relief="flat",
                cursor="hand2", padx=7, pady=5, bd=0
            )


        def crear_tarjeta_grafica(parent, titulo, subtitulo, alto, dibujar):
            tarjeta_g = tk.Frame(
                parent, bg=BLANCO,
                highlightbackground=BORDE, highlightthickness=1
            )

            tk.Label(
                tarjeta_g, text=titulo, font=("Arial", 11, "bold"),
                bg=BLANCO, fg=DOC_TEXTO, anchor="w"
            ).pack(anchor="w", padx=16, pady=(14, 2))

            tk.Label(
                tarjeta_g, text=subtitulo, font=("Arial", 8),
                bg=BLANCO, fg=DOC_GRIS, anchor="w"
            ).pack(anchor="w", padx=16, pady=(0, 8))

            lienzo_g = tk.Canvas(
                tarjeta_g, height=alto, bg=BLANCO,
                highlightthickness=0, bd=0
            )
            lienzo_g.pack(fill="x", padx=12, pady=(0, 12))

            def redibujar(event):
                lienzo_g.delete("all")
                if event.width > 80:
                    dibujar(lienzo_g, event.width, alto)

            lienzo_g.bind("<Configure>", redibujar)
            return tarjeta_g

        def texto_vacio(c, w, h):
            c.create_text(
                w / 2, h / 2, text="Sin datos registrados todavía",
                font=("Arial", 9), fill=DOC_GRIS
            )

        def dibujar_barras(c, w, h):
            datos = pct_por_grupo()
            if not datos:
                texto_vacio(c, w, h)
                return
            izq, der, arr, aba = 34, 10, 16, 26
            ancho_u = w - izq - der
            alto_u = h - arr - aba

            for valor in (0, 25, 50, 75, 100):
                y = arr + alto_u - alto_u * valor / 100
                c.create_line(izq, y, w - der, y, fill="#E8EDF3")
                c.create_text(
                    izq - 6, y, text=str(valor), anchor="e",
                    font=("Arial", 8), fill=DOC_GRIS
                )

            paso = ancho_u / len(datos)
            ancho_b = min(46, paso * 0.55)
            base = arr + alto_u

            for i, (grupo, valor) in enumerate(datos):
                x0 = izq + paso * i + (paso - ancho_b) / 2
                x1 = x0 + ancho_b
                y0 = base - alto_u * valor / 100
                c.create_rectangle(x0, y0, x1, base, fill="#2563EB", outline="")
                c.create_text(
                    (x0 + x1) / 2, y0 - 8, text=f"{valor}%",
                    font=("Arial", 8, "bold"), fill=DOC_TEXTO
                )
                c.create_text(
                    (x0 + x1) / 2, base + 13, text=grupo,
                    font=("Arial", 9), fill=DOC_GRIS
                )

        def dibujar_dona(c, w, h):
            partes = estado_hoy_partes()
            total = sum(v for _, v, _ in partes)
            if total == 0:
                texto_vacio(c, w, h)
                return
            r = max(28, min(h / 2 - 8, (w - 150) / 2))
            grosor = max(12, r * 0.32)
            cx, cy = r + 14, h / 2
            caja = (
                cx - r + grosor / 2, cy - r + grosor / 2,
                cx + r - grosor / 2, cy + r - grosor / 2
            )

            inicio = 90
            for _, valor, color in partes:
                barrido = 360 * valor / total
                c.create_arc(
                    *caja, start=inicio, extent=-min(barrido, 359.9), style="arc",
                    outline=color, width=grosor
                )
                inicio -= barrido

            c.create_text(
                cx, cy - 7, text=str(total),
                font=("Arial", 17, "bold"), fill=DOC_TEXTO
            )
            c.create_text(
                cx, cy + 12, text="alumnos",
                font=("Arial", 8), fill=DOC_GRIS
            )

            lx = cx + r + 24
            for i, (nombre, valor, color) in enumerate(partes):
                y = cy - 34 + i * 34
                c.create_rectangle(lx, y - 5, lx + 10, y + 5, fill=color, outline="")
                c.create_text(
                    lx + 18, y, text=nombre, anchor="w",
                    font=("Arial", 9, "bold"), fill=DOC_TEXTO
                )
                c.create_text(
                    lx + 18, y + 14, text=f"{valor} alumnos", anchor="w",
                    font=("Arial", 8), fill=DOC_GRIS
                )

        def dibujar_hbarras(c, w, h):
            datos = incidencias_por_tipo()
            if not any(v for _, v in datos):
                texto_vacio(c, w, h)
                return
            izq, der = 80, 40
            maximo = max(v for _, v in datos)
            paso = h / len(datos)

            for i, (nombre, valor) in enumerate(datos):
                cy = paso * i + paso / 2
                largo = (w - izq - der) * valor / maximo
                c.create_text(
                    izq - 10, cy, text=nombre, anchor="e",
                    font=("Arial", 9), fill=DOC_GRIS
                )
                c.create_rectangle(
                    izq, cy - 9, izq + largo, cy + 9,
                    fill="#9333EA", outline=""
                )
                c.create_text(
                    izq + largo + 8, cy, text=str(valor), anchor="w",
                    font=("Arial", 9, "bold"), fill=DOC_TEXTO
                )

        def dibujar_linea(c, w, h):
            datos = pct_semana()
            if not datos:
                texto_vacio(c, w, h)
                return
            izq, der, arr, aba = 34, 14, 16, 26
            minimo, maximo = 0, 100
            ancho_u = w - izq - der
            alto_u = h - arr - aba

            for valor in (0, 25, 50, 75, 100):
                y = arr + alto_u - alto_u * (valor - minimo) / (maximo - minimo)
                c.create_line(izq, y, w - der, y, fill="#E8EDF3")
                c.create_text(
                    izq - 6, y, text=str(valor), anchor="e",
                    font=("Arial", 8), fill=DOC_GRIS
                )

            puntos = []
            for i, (dia, valor) in enumerate(datos):
                x = izq + ancho_u * (i + 0.5) / len(datos)
                y = arr + alto_u - alto_u * (valor - minimo) / (maximo - minimo)
                puntos.append((x, y, dia, valor))

            coordenadas = [n for x, y, _, _ in puntos for n in (x, y)]
            if len(puntos) > 1:
                c.create_line(*coordenadas, fill="#0D9488", width=3)

            for x, y, dia, valor in puntos:
                c.create_oval(
                    x - 5, y - 5, x + 5, y + 5,
                    fill="#FFFFFF", outline="#0D9488", width=2
                )
                c.create_text(
                    x, y - 14, text=f"{valor}%",
                    font=("Arial", 8, "bold"), fill=DOC_TEXTO
                )
                c.create_text(
                    x, arr + alto_u + 13, text=dia,
                    font=("Arial", 9), fill=DOC_GRIS
                )


        def pantalla_inicio():
            limpiar_body("Bienvenido, Director de la Primaria Nezahualcoyotl")
            lienzo, cont = crear_area_desplazable(body, FONDO)

            tk.Label(
                cont,
                text="Resumen general",
                font=("Arial", 20, "bold"),
                bg=FONDO,
                fg=DOC_TEXTO
            ).pack(anchor="w", padx=18, pady=(18, 4))

            tk.Label(
                cont,
                text="Consulta los indicadores principales del plantel.",
                font=("Arial", 10),
                bg=FONDO,
                fg=DOC_GRIS
            ).pack(anchor="w", padx=18, pady=(0, 16))

            p_hoy, r_hoy, f_hoy, pend_hoy, n_hoy = asistencia_hoy_conteos()
            registrados_hoy = n_hoy - pend_hoy
            pct_hoy = (
                f"{round(100 * p_hoy / registrados_hoy)}%"
                if registrados_hoy else "0%"
            )

            tarjetas = [
                ("Total docentes", str(len(DOCENTES)), "#2563EB", "Personal del plantel"),
                ("Total grupos", str(len(GRUPOS_ALUMNOS)), "#16A34A", "Grupos registrados"),
                ("Total alumnos", str(n_hoy), "#9333EA", "Alumnos inscritos"),
                ("Cartas compromiso", str(len(DATOS["cartas"])), "#CA8A04", "Cartas registradas"),
                ("Justificantes", str(len(DATOS["justificantes"])), "#E11D48", "Justificantes recibidos"),
                ("Asistencias hoy", f"{p_hoy} / {n_hoy}", "#0D9488", "Registro de asistencia"),
                ("Alumnos en alerta", str(len(alumnos_en_alerta())), "#B91C1C",
                 f"{UMBRAL_ALERTA} o más faltas (retardo = falta)"),
                ("Faltas hoy", str(f_hoy + r_hoy), "#EA580C", f"Incluye {r_hoy} retardo(s)"),
                ("% de asistencia hoy", pct_hoy, "#0369A1", "Sobre alumnos con registro")
            ]

            cuadrilla = tk.Frame(cont, bg=FONDO)
            cuadrilla.pack(fill="x", padx=18, pady=(0, 16))

            for columna in range(3):
                cuadrilla.grid_columnconfigure(columna, weight=1, uniform="tarjetas")

            for indice, (nombre, valor, color, detalle) in enumerate(tarjetas):
                fila = indice // 3
                columna = indice % 3

                tarjeta = tk.Frame(
                    cuadrilla,
                    bg=BLANCO,
                    highlightbackground=BORDE,
                    highlightthickness=1,
                    padx=15,
                    pady=14
                )
                tarjeta.grid(
                    row=fila,
                    column=columna,
                    sticky="nsew",
                    padx=(0 if columna == 0 else 6, 0 if columna == 2 else 6),
                    pady=6
                )

                tk.Frame(
                    tarjeta,
                    bg=color,
                    height=4
                ).pack(fill="x", pady=(0, 13))

                tk.Label(
                    tarjeta,
                    text=nombre.upper(),
                    font=("Arial", 9, "bold"),
                    bg=BLANCO,
                    fg=DOC_GRIS,
                    anchor="w"
                ).pack(anchor="w")

                tk.Label(
                    tarjeta,
                    text=valor,
                    font=("Arial", 23, "bold"),
                    bg=BLANCO,
                    fg=DOC_TEXTO,
                    anchor="w"
                ).pack(anchor="w", pady=(6, 2))

                tk.Label(
                    tarjeta,
                    text=detalle,
                    font=("Arial", 8),
                    bg=BLANCO,
                    fg=DOC_GRIS,
                    anchor="w",
                    wraplength=200,
                    justify="left"
                ).pack(anchor="w")

            tk.Label(
                cont,
                text="Gráficas",
                font=("Arial", 14, "bold"),
                bg=FONDO,
                fg=DOC_TEXTO
            ).pack(anchor="w", padx=18, pady=(4, 2))

            tk.Label(
                cont,
                text="Resumen visual de asistencias e incidencias .",
                font=("Arial", 9),
                bg=FONDO,
                fg=DOC_GRIS
            ).pack(anchor="w", padx=18, pady=(0, 8))

            zona_graficas = tk.Frame(cont, bg=FONDO)
            zona_graficas.pack(fill="x", padx=18, pady=(0, 10))
            zona_graficas.grid_columnconfigure(0, weight=3, uniform="graf")
            zona_graficas.grid_columnconfigure(1, weight=2, uniform="graf")

            crear_tarjeta_grafica(
                zona_graficas, "Asistencia por grupo",
                "Porcentaje promedio de asistencia del mes", 200,
                dibujar_barras
            ).grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=6)

            crear_tarjeta_grafica(
                zona_graficas, "Asistencia de hoy",
                "Estado de los alumnos inscritos", 200, dibujar_dona
            ).grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=6)

            crear_tarjeta_grafica(
                zona_graficas, "Incidencias por tipo",
                "Total registrado en el mes", 160, dibujar_hbarras
            ).grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=6)

            crear_tarjeta_grafica(
                zona_graficas, "Asistencia semanal",
                "Porcentaje de la semana actual", 160, dibujar_linea
            ).grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=6)

            box = tk.Frame(
                cont,
                bg=BLANCO,
                highlightbackground=BORDE,
                highlightthickness=1
            )
            box.pack(fill="x", padx=18, pady=(0, 15))

            inner2 = tk.Frame(box, bg=BLANCO, padx=18, pady=15)
            inner2.pack(fill="x")

            tk.Label(
                inner2,
                text="Últimas actividades",
                font=("Arial", 12, "bold"),
                bg=BLANCO,
                fg=DOC_TEXTO,
                anchor="w"
            ).pack(anchor="w", pady=(0, 8))

            actividades = [
                f"{h.get('fecha', '')} - {h.get('detalle', '')}"
                for h in reversed(DATOS["historial"][-4:])
            ] or ["Sin actividad registrada todavía."]

            for actividad in actividades:
                tk.Label(
                    inner2,
                    text="• " + actividad,
                    font=("Arial", 9),
                    bg=BLANCO,
                    fg=DOC_TEXTO,
                    anchor="w",
                    wraplength=700,
                    justify="left"
                ).pack(anchor="w", pady=3, fill="x")


        def pantalla_docentes():
            limpiar_body(f"Docentes - {len(DOCENTES)} docentes")
            lienzo, contenido = crear_area_desplazable(body, DOC_FONDO)

            tk.Label(
                contenido, text="GESTIÓN ESCOLAR  /  PERSONAL",
                bg=DOC_FONDO, fg=DOC_AZUL,
                font=("Arial", 8, "bold")
            ).pack(anchor="w", padx=22, pady=(19, 5))

            tk.Label(
                contenido, text="Personal docente",
                bg=DOC_FONDO, fg=DOC_TEXTO,
                font=("Arial", 21, "bold")
            ).pack(anchor="w", padx=22)

            tk.Label(
                contenido,
                text="Administra y consulta la información de tus maestros.",
                bg=DOC_FONDO, fg=DOC_GRIS, font=("Arial", 10),
                wraplength=650, justify="left"
            ).pack(anchor="w", padx=22, pady=(4, 15))

            banner = tk.Frame(contenido, bg=DOC_LATERAL)
            banner.pack(fill="x", padx=18, pady=(0, 15))
            banner.grid_columnconfigure(0, weight=1)

            texto_banner = tk.Frame(banner, bg=DOC_LATERAL)
            texto_banner.grid(row=0, column=0, sticky="w", padx=18, pady=17)

            tk.Label(
                texto_banner, text="DIRECTORIO DEL PLANTEL",
                bg=DOC_LATERAL, fg="#9DB9E0",
                font=("Arial", 8, "bold")
            ).pack(anchor="w")

            tk.Label(
                texto_banner, text="Equipo docente",
                bg=DOC_LATERAL, fg=DOC_BLANCO,
                font=("Arial", 17, "bold")
            ).pack(anchor="w", pady=(4, 3))

            tk.Label(
                texto_banner, text="Consulta los datos de cada integrante.",
                bg=DOC_LATERAL, fg="#D0DCEC", font=("Arial", 9),
                wraplength=300, justify="left"
            ).pack(anchor="w")

            contador = tk.Frame(
                banner, bg=DOC_LATERAL_CLARO,
                highlightbackground="#3B5778", highlightthickness=1
            )
            contador.grid(row=0, column=1, padx=16, pady=14)

            tk.Label(
                contador, text=str(len(DOCENTES)),
                bg=DOC_LATERAL_CLARO, fg=DOC_BLANCO,
                font=("Arial", 23, "bold")
            ).pack(padx=20, pady=(10, 0))

            tk.Label(
                contador, text="DOCENTES",
                bg=DOC_LATERAL_CLARO, fg="#C5D5E8",
                font=("Arial", 8, "bold")
            ).pack(padx=12, pady=(0, 10))

            zona_lista = tk.Frame(contenido, bg=DOC_FONDO)
            zona_lista.pack(fill="x", padx=18, pady=(0, 6))

            tk.Label(
                zona_lista, text="Directorio de maestros",
                bg=DOC_FONDO, fg=DOC_TEXTO,
                font=("Arial", 12, "bold")
            ).pack(side="left")

            tk.Label(
                zona_lista, text="REGISTRO ACTUAL",
                bg=DOC_AZUL_CLARO, fg=DOC_AZUL_OSCURO,
                font=("Arial", 8, "bold"), padx=8, pady=4
            ).pack(side="right")

            def cargar_docentes_excel():
                if importar_docentes_excel():
                    pantalla_docentes()

            crear_boton_docente(
                zona_lista, "Imprimir", imprimir_docentes
            ).pack(side="right", padx=(0, 8))
            crear_boton_docente(
                zona_lista, "Plantilla Excel",
                lambda: descargar_plantilla("docentes")
            ).pack(side="right", padx=(0, 8))
            crear_boton_docente(
                zona_lista, "Carga masiva (Excel)", cargar_docentes_excel
            ).pack(side="right", padx=(0, 8))
            crear_boton_docente(
                zona_lista, "＋ Agregar docente", pantalla_agregar_docente
            ).pack(side="right", padx=(0, 8))

            tabla = tk.Frame(contenido, bg=DOC_FONDO)
            tabla.pack(fill="x", padx=18, pady=(0, 15))

            def configurar_columnas(fila):
                fila.grid_columnconfigure(0, weight=5, minsize=120)
                fila.grid_columnconfigure(1, weight=1, minsize=45)
                fila.grid_columnconfigure(2, weight=2, minsize=85)
                fila.grid_columnconfigure(3, weight=0, minsize=150)

            cabecera = tk.Frame(tabla, bg="#E5ECF6")
            cabecera.pack(fill="x", pady=(0, 4))
            configurar_columnas(cabecera)

            for texto, columna in [
                ("DOCENTE", 0), ("GRUPO", 1), ("ENTRADA", 2), ("", 3)
            ]:
                tk.Label(
                    cabecera, text=texto, bg="#E5ECF6", fg=DOC_GRIS,
                    font=("Arial", 8, "bold"),
                    anchor="w" if columna == 0 else "center",
                    padx=8, pady=10
                ).grid(row=0, column=columna, sticky="nsew")

            colores_avatar = [
                ("#E4ECFF", DOC_AZUL_OSCURO),
                ("#DDF6ED", DOC_VERDE),
                ("#FDE8D7", "#C05B22"),
                ("#F0E5FF", "#7951B3"),
                ("#DDF3F8", "#167A91"),
                ("#FCE7F3", "#B83280")
            ]

            if not DOCENTES:
                tk.Label(
                    tabla,
                    text="No hay docentes registrados. Usa «Agregar docente» o «Carga masiva (Excel)».",
                    bg=DOC_BLANCO, fg=DOC_GRIS, font=("Arial", 10),
                    highlightbackground=DOC_BORDE, highlightthickness=1, pady=22
                ).pack(fill="x", pady=2)

            for indice, docente in enumerate(DOCENTES):
                fila = tk.Frame(
                    tabla, bg=DOC_BLANCO,
                    highlightbackground=DOC_BORDE, highlightthickness=1
                )
                fila.pack(fill="x", pady=2)
                configurar_columnas(fila)

                fondo_avatar, texto_avatar = colores_avatar[indice % 6]

                datos_nombre = tk.Frame(fila, bg=DOC_BLANCO)
                datos_nombre.grid(
                    row=0, column=0, sticky="nsew", padx=8, pady=8
                )

                tk.Label(
                    datos_nombre, text=obtener_iniciales(docente["nombre"]),
                    bg=fondo_avatar, fg=texto_avatar,
                    font=("Arial", 9, "bold"), width=3, pady=7
                ).pack(side="left", padx=(0, 8))

                textos = tk.Frame(datos_nombre, bg=DOC_BLANCO)
                textos.pack(side="left", fill="x", expand=True)

                tk.Label(
                    textos, text=docente["nombre"],
                    bg=DOC_BLANCO, fg=DOC_TEXTO,
                    font=("Arial", 9, "bold"), anchor="w",
                    wraplength=210, justify="left"
                ).pack(anchor="w")

                tk.Label(
                    textos, text=docente["puesto"],
                    bg=DOC_BLANCO, fg=DOC_GRIS,
                    font=("Arial", 8), anchor="w"
                ).pack(anchor="w", pady=(2, 0))

                tk.Label(
                    fila, text=docente["grado"],
                    bg=DOC_AZUL_CLARO, fg=DOC_AZUL_OSCURO,
                    font=("Arial", 8, "bold"), padx=5, pady=4
                ).grid(row=0, column=1, padx=3, pady=8, sticky="n")

                tk.Label(
                    fila, text=docente["entrada"],
                    bg=DOC_BLANCO, fg=DOC_GRIS,
                    font=("Arial", 8), anchor="center"
                ).grid(row=0, column=2, sticky="nsew", padx=2, pady=8)

                botones_fila = tk.Frame(fila, bg=DOC_BLANCO)
                botones_fila.grid(row=0, column=3, padx=5, pady=8, sticky="e")

                crear_boton_docente(
                    botones_fila, "Ver perfil",
                    lambda d=docente: mostrar_perfil_docente(d)
                ).pack(side="left", padx=(0, 6))

                crear_boton_docente(
                    botones_fila, "Editar",
                    lambda d=docente: pantalla_formulario_docente(d)
                ).pack(side="left")

            tk.Label(
                contenido, text="Sistema de administración escolar",
                bg=DOC_FONDO, fg=DOC_GRIS, font=("Arial", 8)
            ).pack(anchor="w", padx=22, pady=(0, 15))


        def mostrar_perfil_docente(perfil):
            limpiar_body("Perfil del docente")
            lienzo, contenido = crear_area_desplazable(body, DOC_FONDO)

            tk.Label(
                contenido, text="GESTIÓN ESCOLAR  /  PERFIL",
                bg=DOC_FONDO, fg=DOC_AZUL,
                font=("Arial", 8, "bold")
            ).pack(anchor="w", padx=22, pady=(18, 5))

            crear_boton_docente(
                contenido, "‹  Volver al directorio", pantalla_docentes
            ).pack(anchor="w", padx=18, pady=(0, 12))

            cabecera = tk.Frame(contenido, bg=DOC_LATERAL)
            cabecera.pack(fill="x", padx=18, pady=(0, 14))
            cabecera.grid_columnconfigure(1, weight=1)

            tk.Label(
                cabecera, text=obtener_iniciales(perfil["nombre"]),
                bg=DOC_AZUL, fg=DOC_BLANCO,
                font=("Arial", 20, "bold"), width=4, pady=12
            ).grid(row=0, column=0, padx=16, pady=17)

            datos = tk.Frame(cabecera, bg=DOC_LATERAL)
            datos.grid(row=0, column=1, sticky="nsew", pady=17)

            tk.Label(
                datos, text=perfil["nombre"], bg=DOC_LATERAL,
                fg=DOC_BLANCO, font=("Arial", 15, "bold"),
                wraplength=350, justify="left"
            ).pack(anchor="w")

            tk.Label(
                datos, text=perfil["puesto"], bg=DOC_LATERAL,
                fg="#C5D5E8", font=("Arial", 9)
            ).pack(anchor="w", pady=(4, 6))

            tk.Label(
                datos, text="Número de empleado: " + perfil["numero"],
                bg=DOC_LATERAL, fg="#9DB9E0", font=("Arial", 9)
            ).pack(anchor="w")

            tk.Label(
                cabecera, text="● " + perfil["estado"],
                bg=DOC_VERDE_CLARO, fg=DOC_VERDE,
                font=("Arial", 8, "bold"), padx=8, pady=6
            ).grid(row=0, column=2, padx=13, pady=14, sticky="ne")

            laboral = crear_seccion(
                contenido, "Información laboral",
                "Datos relacionados con las actividades del docente."
            )

            crear_dato(laboral, "Grado y grupo", perfil["grado"], 0, 0)
            crear_dato(laboral, "Fecha de ingreso", perfil["ingreso"], 0, 1)
            crear_dato(laboral, "Hora de entrada", perfil["entrada"], 1, 0)
            crear_dato(laboral, "Hora de salida", perfil["salida"], 1, 1)

            tk.Label(
                contenido, text="CONTROL ESCOLAR",
                bg=DOC_FONDO, fg=DOC_GRIS, font=("Arial", 8)
            ).pack(anchor="w", padx=22, pady=(0, 15))


        def pantalla_agregar_docente():
            pantalla_formulario_docente(None)


        def pantalla_formulario_docente(docente=None):
            editando = docente is not None
            limpiar_body("Editar docente" if editando else "Agregar docente")
            lienzo, contenido = crear_area_desplazable(body, DOC_FONDO)

            def valor(clave, defecto=""):
                if not editando:
                    return defecto
                v = str(docente.get(clave, "") or "")
                return "" if v == "—" else v

            tk.Label(
                contenido, text="GESTIÓN ESCOLAR  /  PERSONAL",
                bg=DOC_FONDO, fg=DOC_AZUL, font=("Arial", 8, "bold")
            ).pack(anchor="w", padx=22, pady=(18, 5))

            if editando:
                crear_boton_docente(
                    contenido, "‹  Volver al perfil",
                    lambda: mostrar_perfil_docente(docente)
                ).pack(anchor="w", padx=18, pady=(0, 12))
            else:
                crear_boton_docente(
                    contenido, "‹  Volver al directorio", pantalla_docentes
                ).pack(anchor="w", padx=18, pady=(0, 12))

            tk.Label(
                contenido,
                text="Editar docente" if editando else "Agregar docente",
                bg=DOC_FONDO, fg=DOC_TEXTO, font=("Arial", 21, "bold")
            ).pack(anchor="w", padx=22)

            tk.Label(
                contenido,
                text="Modifica la información del docente. Los campos con * "
                     "son obligatorios." if editando else
                     "Captura la información que se mostrará en el perfil del "
                     "docente. Los campos con * son obligatorios.",
                bg=DOC_FONDO, fg=DOC_GRIS, font=("Arial", 10),
                wraplength=650, justify="left"
            ).pack(anchor="w", padx=22, pady=(4, 15))

            def bloque(parent, etiqueta, fila, columna):
                b = tk.Frame(parent, bg=DOC_BLANCO)
                b.grid(row=fila, column=columna, sticky="ew", padx=10, pady=9)
                tk.Label(
                    b, text=etiqueta.upper(), bg=DOC_BLANCO, fg=DOC_GRIS,
                    font=("Arial", 8, "bold"), anchor="w"
                ).pack(anchor="w")
                return b

            def campo_texto(parent, etiqueta, fila, columna, inicial=""):
                b = bloque(parent, etiqueta, fila, columna)
                e = tk.Entry(
                    b, font=("Arial", 10), bg="#F8FAFC", fg=DOC_TEXTO,
                    relief="flat", highlightthickness=1,
                    highlightbackground=DOC_BORDE, highlightcolor=DOC_AZUL,
                    insertbackground=DOC_TEXTO
                )
                e.pack(fill="x", pady=(5, 0), ipady=7)
                if inicial:
                    e.insert(0, inicial)
                return e

            def campo_combo(parent, etiqueta, fila, columna, valores, inicial):
                b = bloque(parent, etiqueta, fila, columna)
                c = ttk.Combobox(
                    b, values=valores, state="readonly", font=("Arial", 10)
                )
                c.pack(fill="x", pady=(5, 0), ipady=4)
                c.set(inicial)
                return c

            def campo_fecha(parent, etiqueta, fila, columna, inicial=None):
                b = bloque(parent, etiqueta, fila, columna)
                s = SelectorFecha(
                    b, inicial=inicial, fuente=("Arial", 10), fondo="#F8FAFC",
                    borde=DOC_BORDE, acento=DOC_AZUL,
                    acento_claro=DOC_AZUL_CLARO, texto=DOC_TEXTO,
                    suave=DOC_GRIS, ipady=7
                )
                s.pack(fill="x", pady=(5, 0))
                return s

            SIN_GRUPO = "Sin grupo asignado"

            datos_sec = crear_seccion(
                contenido, "Datos del docente",
                "Nombre y puesto que aparecen en el encabezado del perfil."
            )
            e_nombre = campo_texto(
                datos_sec, "Nombre completo *", 0, 0, valor("nombre")
            )
            e_puesto = campo_texto(
                datos_sec, "Puesto", 0, 1,
                valor("puesto", "Docente de primaria")
            )
            e_numero = campo_texto(
                datos_sec,
                "Número de empleado" if editando
                else "Número de empleado (vacío = automático)",
                1, 0, valor("numero")
            )
            c_estado = campo_combo(
                datos_sec, "Estado", 1, 1,
                ["En servicio", "Licencia", "Baja"],
                valor("estado", "En servicio") or "En servicio"
            )

            laboral_sec = crear_seccion(
                contenido, "Información laboral",
                "Datos relacionados con las actividades del docente."
            )
            grupo_actual = valor("grado") or SIN_GRUPO
            opciones_grupo = [SIN_GRUPO] + list(GRUPOS)
            if grupo_actual not in opciones_grupo:
                opciones_grupo.append(grupo_actual)
            c_grupo = campo_combo(
                laboral_sec, "Grado y grupo", 0, 0, opciones_grupo,
                grupo_actual
            )
            s_ingreso = campo_fecha(
                laboral_sec, "Fecha de ingreso", 0, 1,
                parse_fecha(valor("ingreso")) if editando else None
            )
            e_entrada = campo_texto(
                laboral_sec, "Hora de entrada (HH:MM)", 1, 0, valor("entrada")
            )
            e_salida = campo_texto(
                laboral_sec, "Hora de salida (HH:MM)", 1, 1, valor("salida")
            )
            e_usuario = campo_texto(
                laboral_sec, "Usuario de inicio de sesión *", 2, 0,
                valor("usuario")
            )
            e_contrasena = campo_texto(
                laboral_sec,
                "Contraseña de acceso *" if not editando
                else "Nueva contraseña (vacío = conservar la actual)",
                2, 1
            )
            e_contrasena.config(show="*")

            contacto_sec = crear_seccion(
                contenido, "Contacto y emergencia",
                "Información para comunicación y situaciones de emergencia."
            )
            e_telefono = campo_texto(
                contacto_sec, "Teléfono del docente", 0, 0, valor("telefono")
            )
            e_tel_emerg = campo_texto(
                contacto_sec, "Teléfono de emergencia", 0, 1,
                valor("emergencia")
            )
            e_contacto = campo_texto(
                contacto_sec, "Nombre del contacto de emergencia", 1, 0,
                valor("contacto_nombre")
            )
            e_relacion = campo_texto(
                contacto_sec, "Relación del contacto", 1, 1, valor("contacto")
            )
            e_seguro = campo_texto(
                contacto_sec, "Afiliación médica", 2, 0, valor("seguro")
            )

            def limpio(entrada):
                return " ".join(entrada.get().split())

            def hora_valida(texto):
                try:
                    datetime.strptime(texto, "%H:%M")
                    return True
                except ValueError:
                    return False

            def telefono_valido(texto):
                return len(re.sub(r"\D", "", texto)) >= 7

            def guardar_docente():
                nombre = limpio(e_nombre)
                puesto = limpio(e_puesto) or "Docente de primaria"
                numero = limpio(e_numero)
                entrada_h = limpio(e_entrada)
                salida_h = limpio(e_salida)
                telefono = limpio(e_telefono)
                tel_emerg = limpio(e_tel_emerg)
                usuario_cuenta = limpio(e_usuario)
                contrasena_cuenta = e_contrasena.get()
                grupo_sel = c_grupo.get()
                grado = "—" if grupo_sel in ("", SIN_GRUPO) else grupo_sel

                otros = [d for d in DOCENTES if d is not docente]
                usuario_anterior = (
                    str(docente.get("usuario", "")).strip()
                    if editando else ""
                )
                if usuario_anterior == "—":
                    usuario_anterior = ""

                if not nombre:
                    messagebox.showwarning(
                        "Dato faltante", "Escribe el nombre completo del docente."
                    )
                    return

                for hora, nombre_campo in (
                    (entrada_h, "entrada"), (salida_h, "salida")
                ):
                    if hora and not hora_valida(hora):
                        messagebox.showwarning(
                            "Hora no válida",
                            f"La hora de {nombre_campo} debe tener el formato "
                            "HH:MM, por ejemplo 08:00."
                        )
                        return

                for tel, nombre_campo in (
                    (telefono, "del docente"), (tel_emerg, "de emergencia")
                ):
                    if tel and not telefono_valido(tel):
                        messagebox.showwarning(
                            "Teléfono no válido",
                            f"El teléfono {nombre_campo} debe tener al menos "
                            "7 dígitos."
                        )
                        return

                if any(
                    d.get("nombre", "").casefold() == nombre.casefold()
                    for d in otros
                ):
                    messagebox.showwarning(
                        "Docente existente",
                        "Ya hay un docente registrado con ese nombre."
                    )
                    return

                usados = {d.get("numero") for d in otros}
                if numero:
                    if numero in usados:
                        messagebox.showwarning(
                            "Número repetido",
                            "Ese número de empleado ya está asignado a otro docente."
                        )
                        return
                elif editando and docente.get("numero"):
                    numero = docente["numero"]
                else:
                    n = len(DOCENTES) + 1
                    while f"EMP-{n:03d}" in usados:
                        n += 1
                    numero = f"EMP-{n:03d}"

                if not usuario_cuenta:
                    messagebox.showwarning(
                        "Usuario obligatorio",
                        "Asigna un usuario para que el docente pueda iniciar sesión."
                    )
                    return

                if usuario_cuenta.casefold() in (
                    USUARIO_DIRECTOR.casefold(), USUARIO_DOCENTE.casefold()
                ):
                    messagebox.showwarning(
                        "Usuario reservado",
                        "Ese usuario está reservado. Escribe otro usuario."
                    )
                    return

                if any(
                    str(d.get("usuario", "")).casefold() == usuario_cuenta.casefold()
                    for d in otros
                ):
                    messagebox.showwarning(
                        "Usuario repetido",
                        "Ese usuario ya está enlazado a otro docente."
                    )
                    return

                cuenta_anterior, datos_cuenta_anterior = (
                    _buscar_cuenta(usuario_anterior) if usuario_anterior else (None, None)
                )
                cuenta_existente, datos_cuenta_existente = _buscar_cuenta(usuario_cuenta)

                misma_cuenta = bool(
                    cuenta_anterior and cuenta_existente
                    and cuenta_anterior == cuenta_existente
                )
                if cuenta_existente and not misma_cuenta:
                    messagebox.showwarning(
                        "Usuario ocupado",
                        "Ese nombre de usuario ya pertenece a otra cuenta."
                    )
                    return

                if not editando and len(contrasena_cuenta) < 8:
                    messagebox.showwarning(
                        "Contraseña obligatoria",
                        "La contraseña debe tener al menos 8 caracteres."
                    )
                    return

                if editando and not cuenta_anterior and len(contrasena_cuenta) < 8:
                    messagebox.showwarning(
                        "Contraseña obligatoria",
                        "Este docente todavía no tiene una cuenta. "
                        "Escribe una contraseña de al menos 8 caracteres."
                    )
                    return

                if contrasena_cuenta and len(contrasena_cuenta) < 8:
                    messagebox.showwarning(
                        "Contraseña corta",
                        "La contraseña debe tener al menos 8 caracteres."
                    )
                    return

                if grado != "—":
                    ocupado = next(
                        (d for d in otros if d.get("grado") == grado), None
                    )
                    if ocupado:
                        messagebox.showwarning(
                            "Grupo ocupado",
                            f"El grupo {grado} ya está asignado a "
                            f"{ocupado.get('nombre', 'otro docente')}.\n\n"
                            "Elige otro grupo o déjalo sin asignar."
                        )
                        return

                registro = {
                    "numero": numero,
                    "nombre": nombre,
                    "puesto": puesto,
                    "grado": grado,
                    "entrada": entrada_h or "—",
                    "salida": salida_h or "—",
                    "telefono": telefono or "—",
                    "contacto_nombre": limpio(e_contacto) or "—",
                    "emergencia": tel_emerg or "—",
                    "contacto": limpio(e_relacion) or "—",
                    "seguro": limpio(e_seguro) or "—",
                    "ingreso": s_ingreso.get().strip() or "—",
                    "usuario": usuario_cuenta or "—",
                    "estado": c_estado.get() or "En servicio"
                }

                respaldo_usuarios = copy.deepcopy(usuarios_guardados)
                historial_previo = len(DATOS["historial"])
                respaldo_docente = dict(docente) if editando else None

                # Crear o actualizar la cuenta vinculada al docente.
                if misma_cuenta:
                    datos_cuenta = dict(datos_cuenta_anterior)
                    usuarios_guardados.pop(cuenta_anterior, None)
                elif cuenta_anterior and cuenta_anterior in usuarios_guardados:
                    datos_cuenta = dict(datos_cuenta_anterior)
                    usuarios_guardados.pop(cuenta_anterior, None)
                else:
                    datos_cuenta = {}

                if contrasena_cuenta:
                    sal, hash_contra = crear_hash(contrasena_cuenta)
                    datos_cuenta["sal"] = sal
                    datos_cuenta["hash"] = hash_contra

                datos_cuenta["rol"] = "Maestro"
                datos_cuenta["nombre"] = nombre
                usuarios_guardados[usuario_cuenta] = datos_cuenta

                if editando:
                    docente.update(registro)
                    DATOS["historial"].append({
                        "fecha": hoy_texto(), "tipo": "Docente",
                        "detalle": f"Docente editado · {nombre}",
                        "grupo": grado, "quien": "Dirección"
                    })
                else:
                    DOCENTES.append(registro)
                    DATOS["historial"].append({
                        "fecha": hoy_texto(), "tipo": "Docente",
                        "detalle": f"Docente agregado · {nombre}",
                        "grupo": grado, "quien": "Dirección"
                    })

                if not guardar_usuarios() or not guardar_datos():
                    usuarios_guardados.clear()
                    usuarios_guardados.update(respaldo_usuarios)
                    guardar_usuarios()

                    if editando:
                        docente.clear()
                        docente.update(respaldo_docente)
                    elif registro in DOCENTES:
                        DOCENTES.remove(registro)

                    del DATOS["historial"][historial_previo:]
                    guardar_datos()
                    return

                if editando:
                    messagebox.showinfo(
                        "Docente actualizado",
                        f"Los datos de {nombre} y su cuenta se actualizaron correctamente."
                    )
                    mostrar_perfil_docente(docente)
                else:
                    messagebox.showinfo(
                        "Docente agregado",
                        f"{nombre} se registró correctamente y ya tiene una cuenta de acceso."
                    )
                    mostrar_perfil_docente(registro)

            acciones_form = tk.Frame(contenido, bg=DOC_FONDO)
            acciones_form.pack(fill="x", padx=18, pady=(0, 15))

            crear_boton_docente(
                acciones_form,
                "Guardar cambios" if editando else "Guardar docente",
                guardar_docente
            ).pack(side="right")

            tk.Button(
                acciones_form, text="Cancelar",
                command=(
                    (lambda: mostrar_perfil_docente(docente))
                    if editando else pantalla_docentes
                ),
                bg=DOC_AZUL_CLARO, fg=DOC_AZUL_OSCURO,
                activebackground="#D4E3FF", activeforeground=DOC_AZUL_OSCURO,
                font=("Arial", 8, "bold"), relief="flat", cursor="hand2",
                padx=7, pady=5, bd=0
            ).pack(side="right", padx=(0, 8))

            e_nombre.focus_set()


        def pantalla_listado(
            titulo_ventana, migas, titulo, descripcion, columnas, anchos,
            filas, vacio, imprimir_sel=None
        ):
            limpiar_body(titulo_ventana)
            lienzo, contenido = crear_area_desplazable(body, DOC_FONDO)

            tk.Label(
                contenido, text=migas, bg=DOC_FONDO, fg=DOC_AZUL,
                font=("Arial", 8, "bold")
            ).pack(anchor="w", padx=22, pady=(19, 5))

            tk.Label(
                contenido, text=titulo, bg=DOC_FONDO, fg=DOC_TEXTO,
                font=("Arial", 21, "bold")
            ).pack(anchor="w", padx=22)

            tk.Label(
                contenido, text=descripcion, bg=DOC_FONDO, fg=DOC_GRIS,
                font=("Arial", 10), wraplength=650, justify="left"
            ).pack(anchor="w", padx=22, pady=(4, 15))

            barra_acciones = tk.Frame(contenido, bg=DOC_FONDO)
            barra_acciones.pack(fill="x", padx=18, pady=(0, 8))

            tk.Label(
                barra_acciones, text=f"{len(filas)} registro(s)",
                bg=DOC_FONDO, fg=DOC_GRIS, font=("Arial", 9, "bold")
            ).pack(side="left")

            marco = tk.Frame(
                contenido, bg=DOC_BLANCO,
                highlightbackground=DOC_BORDE, highlightthickness=1
            )
            marco.pack(fill="x", padx=18, pady=(0, 15))

            tabla = None
            if not filas:
                tk.Label(
                    marco, text=vacio, bg=DOC_BLANCO, fg=DOC_GRIS,
                    font=("Arial", 10)
                ).pack(padx=16, pady=30)
            else:
                ids = [str(i) for i in range(len(columnas))]
                tabla = ttk.Treeview(
                    marco, columns=ids, show="headings",
                    height=min(max(len(filas), 3), 14), selectmode="browse"
                )
                for ident, texto, ancho in zip(ids, columnas, anchos):
                    tabla.heading(ident, text=texto)
                    tabla.column(ident, width=ancho, minwidth=50, anchor="w", stretch=True)
                barra_v = ttk.Scrollbar(marco, orient="vertical", command=tabla.yview)
                tabla.configure(yscrollcommand=barra_v.set)
                tabla.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
                barra_v.pack(side="right", fill="y", pady=8)
                for fila_datos in filas:
                    tabla.insert("", "end", values=[str(v) for v in fila_datos])

            def imprimir_todo():
                imprimir_tabla(titulo, descripcion, columnas, filas)

            def exportar():
                exportar_excel(columnas, filas, titulo)

            def imprimir_seleccion():
                if tabla is None or not tabla.selection():
                    messagebox.showwarning(
                        "Sin selección", "Selecciona un registro de la tabla."
                    )
                    return
                imprimir_sel(tabla.index(tabla.selection()[0]))

            crear_boton_docente(
                barra_acciones, "Imprimir todo", imprimir_todo
            ).pack(side="right")
            if imprimir_sel is not None:
                crear_boton_docente(
                    barra_acciones, "Imprimir seleccionado", imprimir_seleccion
                ).pack(side="right", padx=(0, 8))
            crear_boton_docente(
                barra_acciones, "Exportar a Excel", exportar
            ).pack(side="right", padx=(0, 8))

        def pantalla_asistencias():
            filas = [
                (r["grupo"] or "—", r["alumno"], r["asistio"], r["retardo"],
                 r["falto"], r["total"],
                 "ALERTA" if r["total"] >= UMBRAL_ALERTA else "Normal")
                for r in resumen_alumnos()
            ]
            pantalla_listado(
                "Registro de asistencias", "GESTIÓN ESCOLAR  /  ASISTENCIA",
                "Registro de asistencias",
                "Resumen acumulado por alumno. Un retardo cuenta como falta; "
                f"con {UMBRAL_ALERTA} faltas se activa una alerta.",
                ["Grupo", "Alumno", "Asistencias", "Retardos", "Faltas",
                 "Faltas acumuladas", "Estado"],
                [70, 230, 90, 80, 70, 120, 90], filas,
                "Aún no hay alumnos. Usa la carga masiva en «Administrar grupos»."
            )

        def pantalla_alertas():
            alertas = alumnos_en_alerta()
            filas = [
                (a["grupo"] or "—", a["alumno"], a["faltas"], a["retardos"],
                 a["total"], a["ultima"] or "—")
                for a in alertas
            ]
            pantalla_listado(
                "Alertas de inasistencias", "GESTIÓN ESCOLAR  /  ALERTAS",
                "Alertas de inasistencias",
                f"Alumnos con {UMBRAL_ALERTA} o más faltas acumuladas "
                "(un retardo cuenta como falta).",
                ["Grupo", "Alumno", "Faltas", "Retardos", "Total de faltas",
                 "Última fecha"],
                [70, 250, 80, 80, 120, 110], filas,
                "No hay alumnos en alerta.",
                imprimir_sel=lambda i: imprimir_alerta(alertas[i])
            )

        def pantalla_cartas():
            limpiar_body("Generar carta compromiso")
            lienzo, contenido = crear_area_desplazable(body, DOC_FONDO)

            carta_generada = {"texto": "", "html": ""}
            grupo_var = tk.StringVar()
            tutor_var = tk.StringVar()
            lugar_var = tk.StringVar(value="Cd. Nezahualcóyotl, Méx.")
            motivos_vars = {m: tk.BooleanVar() for m in MOTIVOS_CARTA}

            tk.Label(
                contenido, text="GESTIÓN ESCOLAR  /  DOCUMENTACIÓN",
                bg=DOC_FONDO, fg=DOC_AZUL, font=("Arial", 8, "bold")
            ).pack(anchor="w", padx=22, pady=(19, 5))

            tk.Label(
                contenido, text="Carta compromiso de acompañamiento escolar",
                bg=DOC_FONDO, fg=DOC_TEXTO, font=("Arial", 21, "bold")
            ).pack(anchor="w", padx=22)

            tk.Label(
                contenido,
                text="Completa los datos y marca la situación detectada; "
                     "los compromisos de la familia y la escuela ya vienen incluidos.",
                bg=DOC_FONDO, fg=DOC_GRIS, font=("Arial", 10),
                wraplength=650, justify="left"
            ).pack(anchor="w", padx=22, pady=(4, 15))

            formulario = crear_seccion(
                contenido, "Datos de la carta",
                "Alumno, tutor, lugar, fecha y situación detectada."
            )

            def etiqueta_campo(texto, fila, columna, ancho=1):
                tk.Label(
                    formulario, text=texto.upper(), bg=DOC_BLANCO,
                    fg=DOC_GRIS, font=("Arial", 8, "bold")
                ).grid(
                    row=fila, column=columna, columnspan=ancho,
                    sticky="w", padx=10, pady=(8, 4)
                )

            def crear_entrada(variable, fila, columna):
                e = tk.Entry(
                    formulario, textvariable=variable, font=("Arial", 10),
                    bg="#F8FAFC", fg=DOC_TEXTO, relief="flat",
                    highlightthickness=1, highlightbackground=DOC_BORDE,
                    highlightcolor=DOC_AZUL
                )
                e.grid(
                    row=fila, column=columna, sticky="ew",
                    padx=10, pady=(0, 10), ipady=8
                )
                return e

            etiqueta_campo("Alumno/a", 0, 0)
            alumno = BuscadorAlumno(
                formulario, ALUMNOS, fuente=("Arial", 10), fondo="#F8FAFC",
                borde=DOC_BORDE, acento=DOC_AZUL, acento_claro=DOC_AZUL_CLARO,
                texto=DOC_TEXTO, suave=DOC_GRIS, ipady=8
            )
            alumno.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 10))

            etiqueta_campo("Grado y grupo", 0, 1)
            grupo = ttk.Combobox(
                formulario, textvariable=grupo_var, values=GRUPOS,
                state="readonly", font=("Arial", 10)
            )
            grupo.grid(row=1, column=1, sticky="ew", padx=10, pady=(0, 10), ipady=5)
            grupo.set("Selecciona un grupo...")

            etiqueta_campo("Nombre de madre, padre o tutor/a", 2, 0)
            crear_entrada(tutor_var, 3, 0)

            etiqueta_campo("Lugar", 2, 1)
            crear_entrada(lugar_var, 3, 1)

            etiqueta_campo("Fecha", 4, 0)
            selector_fecha = SelectorFecha(
                formulario, fuente=("Arial", 10), fondo="#F8FAFC",
                borde=DOC_BORDE, acento=DOC_AZUL, acento_claro=DOC_AZUL_CLARO,
                texto=DOC_TEXTO, suave=DOC_GRIS, ipady=8
            )
            selector_fecha.grid(row=5, column=0, sticky="ew", padx=10, pady=(0, 10))

            etiqueta_campo("Situación detectada (marca las que apliquen)", 6, 0, 2)
            marco_checks = tk.Frame(formulario, bg=DOC_BLANCO)
            marco_checks.grid(
                row=7, column=0, columnspan=2, sticky="w",
                padx=10, pady=(0, 10)
            )
            for motivo_c in MOTIVOS_CARTA:
                tk.Checkbutton(
                    marco_checks, text=motivo_c, variable=motivos_vars[motivo_c],
                    bg=DOC_BLANCO, fg=DOC_TEXTO, activebackground=DOC_BLANCO,
                    selectcolor=DOC_BLANCO, font=("Arial", 10), cursor="hand2",
                    anchor="w"
                ).pack(anchor="w", pady=2)

            etiqueta_campo("Observaciones adicionales (opcional)", 8, 0, 2)
            observ_texto = tk.Text(
                formulario, height=3, font=("Arial", 10), bg="#F8FAFC",
                fg=DOC_TEXTO, relief="flat", wrap="word",
                highlightbackground=DOC_BORDE, highlightthickness=1,
                insertbackground=DOC_TEXTO
            )
            observ_texto.grid(
                row=9, column=0, columnspan=2, sticky="ew",
                padx=10, pady=(0, 15)
            )

            tk.Label(
                contenido, text="VISTA PREVIA DEL DOCUMENTO",
                bg=DOC_FONDO, fg=DOC_TEXTO, font=("Arial", 11, "bold")
            ).pack(anchor="w", padx=22, pady=(0, 8))

            vista = tk.Text(
                contenido, height=26, font=("Arial", 10), bg=DOC_BLANCO,
                fg=DOC_TEXTO, relief="flat", wrap="word", padx=16, pady=14,
                highlightbackground=DOC_BORDE, highlightthickness=1
            )
            vista.pack(fill="x", padx=18, pady=(0, 12))
            vista.insert(
                "1.0",
                "Aquí aparecerá la carta cuando completes los datos y "
                "pulses «Generar carta»."
            )
            vista.configure(state="disabled")

            def reunir_datos():
                alumno_nombre = alumno.get().strip()
                grupo_nombre = grupo_var.get().strip()
                if grupo_nombre in ("", "Selecciona un grupo..."):
                    grupo_nombre = grupo_de(alumno_nombre)
                tutor_nombre = tutor_var.get().strip()
                lugar = lugar_var.get().strip()
                fecha = selector_fecha.get().strip()
                marcados = [m for m, v in motivos_vars.items() if v.get()]
                obs = observ_texto.get("1.0", "end").strip()

                if (
                    alumno_nombre not in ALUMNOS or not grupo_nombre
                    or not tutor_nombre or not fecha or not lugar
                ):
                    messagebox.showwarning(
                        "Datos incompletos",
                        "Selecciona al alumno, indica el grupo, el nombre del "
                        "tutor, el lugar y la fecha."
                    )
                    return None
                if not marcados:
                    messagebox.showwarning(
                        "Datos incompletos",
                        "Marca al menos una situación detectada."
                    )
                    return None
                return (
                    lugar, fecha, tutor_nombre, alumno_nombre,
                    grupo_nombre, marcados, obs
                )

            def generar_carta():
                datos = reunir_datos()
                if datos is None:
                    return
                lugar, fecha, tutor, alum, grp, marcados, obs = datos
                carta_generada["texto"] = texto_carta(*datos)
                carta_generada["html"] = html_carta(*datos)

                DATOS["cartas"].append({
                    "fecha": fecha, "alumno": alum, "grupo": grp,
                    "tutor": tutor,
                    "motivo": ", ".join(marcados) + (f". {obs}" if obs else ""),
                    "acuerdos": "Compromisos estándar de la familia y de la escuela"
                })
                registrar_historial(
                    "Carta compromiso", f"Carta compromiso · {alum}",
                    grp, "Dirección"
                )
                vista.configure(state="normal")
                vista.delete("1.0", "end")
                vista.insert("1.0", carta_generada["texto"])
                vista.configure(state="disabled")
                messagebox.showinfo(
                    "Carta generada",
                    "La carta compromiso se generó correctamente.\n"
                    "Puedes revisarla, guardarla o imprimirla."
                )

            def guardar_carta():
                if not carta_generada["texto"]:
                    messagebox.showwarning(
                        "Sin documento",
                        "Primero debes generar la carta compromiso."
                    )
                    return
                ruta = filedialog.asksaveasfilename(
                    title="Guardar carta compromiso", defaultextension=".txt",
                    filetypes=[
                        ("Documento de texto", "*.txt"),
                        ("Todos los archivos", "*.*")
                    ],
                    initialfile="carta_compromiso.txt"
                )
                if not ruta:
                    return
                try:
                    with open(ruta, "w", encoding="utf-8") as archivo:
                        archivo.write(carta_generada["texto"])
                    messagebox.showinfo(
                        "Documento guardado",
                        "La carta se guardó correctamente."
                    )
                except OSError as error:
                    messagebox.showerror(
                        "Error al guardar",
                        f"No se pudo guardar el documento:\n{error}"
                    )

            def imprimir_carta():
                if not carta_generada["html"]:
                    messagebox.showwarning(
                        "Sin documento",
                        "Primero debes generar la carta compromiso."
                    )
                    return
                imprimir_html("Carta compromiso", carta_generada["html"])

            acciones = tk.Frame(contenido, bg=DOC_FONDO)
            acciones.pack(fill="x", padx=18, pady=(0, 15))

            def crear_boton_carta(parent, texto, color, comando):
                return tk.Button(
                    parent, text=texto, command=comando,
                    bg=color, fg="#000000", activebackground=color,
                    activeforeground="#000000", font=("Arial", 9, "bold"),
                    relief="flat", bd=0, cursor="hand2",
                    padx=14, pady=10
                )

            crear_boton_carta(
                acciones, "Generar carta", DOC_AZUL, generar_carta
            ).pack(side="left", padx=(0, 8))

            crear_boton_carta(
                acciones, "Guardar documento", DOC_VERDE_CLARO, guardar_carta
            ).pack(side="left", padx=8)

            crear_boton_carta(
                acciones, "Imprimir", DOC_AZUL_CLARO, imprimir_carta
            ).pack(side="left", padx=8)

            tk.Label(
                contenido, text="CONTROL ESCOLAR  •  Documento escolar",
                bg=DOC_FONDO, fg=DOC_GRIS, font=("Arial", 8)
            ).pack(anchor="w", padx=22, pady=(0, 15))


        def pantalla_justificantes():
            registros = DATOS["justificantes"]
            filas = [
                (r.get("fecha", ""), r.get("alumno", ""), r.get("grupo", ""),
                 r.get("tipo", ""), r.get("motivo", "").replace("\n", " "),
                 r.get("registro", ""))
                for r in registros
            ]
            pantalla_listado(
                "Justificantes", "GESTIÓN ESCOLAR  /  DOCUMENTACIÓN",
                "Justificantes",
                "Consulta e imprime los justificantes registrados por los docentes.",
                ["Fecha", "Alumno", "Grupo", "Tipo", "Motivo", "Registró"],
                [90, 190, 60, 90, 300, 140], filas,
                "Aún no hay justificantes registrados.",
                imprimir_sel=lambda i: imprimir_justificante(registros[i])
            )

        def pantalla_perfil():
            limpiar_body("Mi perfil")
            lienzo, contenido = crear_area_desplazable(body, DOC_FONDO)

            tk.Label(
                contenido,
                text="GESTIÓN ESCOLAR  /  PERFIL",
                bg=DOC_FONDO,
                fg=DOC_AZUL,
                font=("Arial", 8, "bold")
            ).pack(anchor="w", padx=22, pady=(18, 5))

            cabecera = tk.Frame(contenido, bg=DOC_LATERAL)
            cabecera.pack(fill="x", padx=18, pady=(0, 14))
            cabecera.grid_columnconfigure(1, weight=1)

            tk.Label(
                cabecera,
                text=obtener_iniciales(DIRECTOR["nombre"]),
                bg=DOC_AZUL,
                fg=DOC_BLANCO,
                font=("Arial", 20, "bold"),
                width=4,
                pady=12
            ).grid(row=0, column=0, padx=16, pady=17)

            datos = tk.Frame(cabecera, bg=DOC_LATERAL)
            datos.grid(row=0, column=1, sticky="nsew", pady=17)

            tk.Label(
                datos,
                text=DIRECTOR["nombre"],
                bg=DOC_LATERAL,
                fg=DOC_BLANCO,
                font=("Arial", 15, "bold"),
                wraplength=350,
                justify="left"
            ).pack(anchor="w")

            tk.Label(
                datos,
                text=DIRECTOR["puesto"],
                bg=DOC_LATERAL,
                fg="#C5D5E8",
                font=("Arial", 9)
            ).pack(anchor="w", pady=(4, 6))

            tk.Label(
                datos,
                text="Número de empleado: " + DIRECTOR["numero"],
                bg=DOC_LATERAL,
                fg="#9DB9E0",
                font=("Arial", 9)
            ).pack(anchor="w")

            tk.Label(
                cabecera,
                text="● " + DIRECTOR["estado"],
                bg=DOC_VERDE_CLARO,
                fg=DOC_VERDE,
                font=("Arial", 8, "bold"),
                padx=8,
                pady=6
            ).grid(row=0, column=2, padx=13, pady=14, sticky="ne")

            informacion = crear_seccion(
                contenido,
                "Información del director",
                "Datos generales del responsable de la dirección escolar."
            )

            crear_dato(
                informacion, "Nombre completo",
                DIRECTOR["nombre"], 0, 0
            )
            crear_dato(
                informacion, "Cargo",
                DIRECTOR["puesto"], 0, 1
            )
            crear_dato(
                informacion, "Número de empleado",
                DIRECTOR["numero"], 1, 0
            )
            crear_dato(
                informacion, "Fecha de ingreso",
                DIRECTOR["ingreso"], 1, 1
            )

            contacto = crear_seccion(
                contenido,
                "Contacto",
                "Información para la comunicación con la dirección del plantel."
            )

            crear_dato(
                contacto, "Correo electrónico",
                DIRECTOR["correo"], 0, 0
            )
            crear_dato(
                contacto, "Teléfono",
                DIRECTOR["telefono"], 0, 1
            )

            plantel = crear_seccion(
                contenido,
                "Información del plantel",
                "Datos del centro educativo en el que desempeña sus funciones."
            )

            crear_dato(
                plantel, "Nombre del plantel",
                DIRECTOR["plantel"], 0, 0
            )
            crear_dato(
                plantel, "Área",
                DIRECTOR["area"], 0, 1
            )

            tk.Label(
                contenido,
                text="CONTROL ESCOLAR  •  Perfil del director",
                bg=DOC_FONDO,
                fg=DOC_GRIS,
                font=("Arial", 8)
            ).pack(anchor="w", padx=22, pady=(0, 15))


        def pantalla_grupos():
            limpiar_body("Administrar grupos")
            lienzo, cont = crear_area_desplazable(body, DOC_FONDO)

            tk.Label(
                cont, text="GESTIÓN ESCOLAR  /  ORGANIZACIÓN",
                bg=DOC_FONDO, fg=DOC_AZUL,
                font=("Arial", 8, "bold")
            ).pack(anchor="w", padx=22, pady=(19, 5))

            tk.Label(
                cont, text="Administrar grupos",
                bg=DOC_FONDO, fg=DOC_TEXTO,
                font=("Arial", 21, "bold")
            ).pack(anchor="w", padx=22)

            tk.Label(
                cont,
                text="Crea grupos escolares y administra la lista de alumnos.",
                bg=DOC_FONDO, fg=DOC_GRIS, font=("Arial", 10),
                wraplength=650, justify="left"
            ).pack(anchor="w", padx=22, pady=(4, 15))

            principal = tk.Frame(cont, bg=DOC_FONDO)
            principal.pack(fill="both", expand=True, padx=18, pady=(0, 15))
            principal.grid_columnconfigure(0, weight=1, minsize=190)
            principal.grid_columnconfigure(1, weight=2, minsize=260)

            panel_grupos = tk.Frame(
                principal, bg=DOC_BLANCO,
                highlightbackground=DOC_BORDE, highlightthickness=1
            )
            panel_grupos.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

            tk.Label(
                panel_grupos, text="Grupos registrados",
                bg=DOC_BLANCO, fg=DOC_TEXTO,
                font=("Arial", 12, "bold")
            ).pack(anchor="w", padx=14, pady=(15, 4))

            tk.Label(
                panel_grupos,
                text="Selecciona un grupo para ver sus alumnos.",
                bg=DOC_BLANCO, fg=DOC_GRIS, font=("Arial", 9),
                wraplength=210, justify="left"
            ).pack(anchor="w", padx=14, pady=(0, 10))

            marco_lista = tk.Frame(panel_grupos, bg=DOC_BLANCO)
            marco_lista.pack(fill="both", expand=True, padx=12, pady=(0, 12))

            lista_grupos = tk.Listbox(
                marco_lista, font=("Arial", 10), bg="#F8FAFC",
                fg=DOC_TEXTO, selectbackground=DOC_AZUL,
                selectforeground=DOC_BLANCO, relief="flat",
                highlightthickness=1, highlightbackground=DOC_BORDE,
                activestyle="none", height=9, exportselection=False
            )
            barra_lista = ttk.Scrollbar(
                marco_lista, orient="vertical", command=lista_grupos.yview
            )
            lista_grupos.configure(yscrollcommand=barra_lista.set)
            lista_grupos.pack(side="left", fill="both", expand=True)
            barra_lista.pack(side="right", fill="y")

            tk.Label(
                panel_grupos, text="Nombre del grupo",
                bg=DOC_BLANCO, fg=DOC_GRIS, font=("Arial", 8, "bold")
            ).pack(anchor="w", padx=12, pady=(2, 4))

            entrada_grupo = tk.Entry(
                panel_grupos, font=("Arial", 10), bg="#F8FAFC",
                fg=DOC_TEXTO, relief="flat", highlightthickness=1,
                highlightbackground=DOC_BORDE, highlightcolor=DOC_AZUL
            )
            entrada_grupo.pack(fill="x", padx=12, pady=(0, 10), ipady=7)

            panel_alumnos = tk.Frame(
                principal, bg=DOC_BLANCO,
                highlightbackground=DOC_BORDE, highlightthickness=1
            )
            panel_alumnos.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

            tk.Label(
                panel_alumnos, text="Alumnos del grupo",
                bg=DOC_BLANCO, fg=DOC_TEXTO,
                font=("Arial", 12, "bold")
            ).pack(anchor="w", padx=15, pady=(15, 4))

            etiqueta_grupo = tk.Label(
                panel_alumnos, text="Selecciona un grupo",
                bg=DOC_AZUL_CLARO, fg=DOC_AZUL_OSCURO,
                font=("Arial", 9, "bold"), padx=10, pady=7
            )
            etiqueta_grupo.pack(anchor="w", padx=15, pady=(4, 10))

            tk.Label(
                panel_alumnos, text="Buscar alumno por nombre",
                bg=DOC_BLANCO, fg=DOC_GRIS, font=("Arial", 8, "bold")
            ).pack(anchor="w", padx=15, pady=(0, 4))

            buscar_var = tk.StringVar()

            entrada_busqueda = tk.Entry(
                panel_alumnos, textvariable=buscar_var, font=("Arial", 10),
                bg="#F8FAFC", fg=DOC_TEXTO, relief="flat",
                highlightthickness=1, highlightbackground=DOC_BORDE,
                highlightcolor=DOC_AZUL
            )
            entrada_busqueda.pack(fill="x", padx=15, pady=(0, 10), ipady=8)

            marco_tabla = tk.Frame(panel_alumnos, bg=DOC_BLANCO)
            marco_tabla.pack(fill="both", expand=True, padx=12)

            tabla_alumnos = ttk.Treeview(
                marco_tabla, columns=("numero", "nombre"),
                show="headings", height=9, selectmode="browse"
            )
            tabla_alumnos.heading("numero", text="N.º")
            tabla_alumnos.heading("nombre", text="Nombre del alumno")
            tabla_alumnos.column(
                "numero", width=45, minwidth=40,
                anchor="center", stretch=False
            )
            tabla_alumnos.column(
                "nombre", width=230, minwidth=120,
                anchor="w", stretch=True
            )

            barra_tabla = ttk.Scrollbar(
                marco_tabla, orient="vertical", command=tabla_alumnos.yview
            )
            tabla_alumnos.configure(yscrollcommand=barra_tabla.set)
            tabla_alumnos.pack(side="left", fill="both", expand=True)
            barra_tabla.pack(side="right", fill="y")

            etiqueta_total = tk.Label(
                panel_alumnos, text="Total de alumnos: 0",
                bg=DOC_BLANCO, fg=DOC_GRIS, font=("Arial", 9, "bold")
            )
            etiqueta_total.pack(anchor="w", padx=15, pady=10)

            tk.Frame(panel_alumnos, bg=DOC_BORDE, height=1).pack(
                fill="x", padx=12
            )

            tk.Label(
                panel_alumnos, text="Nombre del alumno",
                bg=DOC_BLANCO, fg=DOC_GRIS, font=("Arial", 8, "bold")
            ).pack(anchor="w", padx=15, pady=(12, 4))

            entrada_alumno = tk.Entry(
                panel_alumnos, font=("Arial", 10), bg="#F8FAFC",
                fg=DOC_TEXTO, relief="flat", highlightthickness=1,
                highlightbackground=DOC_BORDE, highlightcolor=DOC_AZUL
            )
            entrada_alumno.pack(fill="x", padx=15, pady=(0, 12), ipady=8)

            def grupo_seleccionado():
                seleccion = lista_grupos.curselection()
                return lista_grupos.get(seleccion[0]) if seleccion else None

            def nombre_seleccionado():
                seleccion = tabla_alumnos.selection()
                if not seleccion:
                    return None
                return tabla_alumnos.item(seleccion[0], "values")[1]

            def actualizar_tabla():
                grupo = grupo_seleccionado()
                busqueda = normalizar_texto(buscar_var.get().strip())

                for elemento in tabla_alumnos.get_children():
                    tabla_alumnos.delete(elemento)

                if grupo is None or grupo not in GRUPOS_ALUMNOS:
                    etiqueta_grupo.config(text="Selecciona un grupo")
                    etiqueta_total.config(text="Total de alumnos: 0")
                    return

                etiqueta_grupo.config(text="Grupo: " + grupo)

                filtrados = [
                    nombre for nombre in GRUPOS_ALUMNOS[grupo]
                    if busqueda in normalizar_texto(nombre)
                ]

                for numero, nombre in enumerate(filtrados, start=1):
                    tabla_alumnos.insert("", "end", values=(numero, nombre))

                if busqueda:
                    etiqueta_total.config(
                        text=f"Alumnos encontrados: {len(filtrados)} de "
                             f"{len(GRUPOS_ALUMNOS[grupo])}"
                    )
                else:
                    etiqueta_total.config(
                        text=f"Total de alumnos: {len(GRUPOS_ALUMNOS[grupo])}"
                    )

            def actualizar_lista(seleccionar=None):
                lista_grupos.delete(0, "end")
                nombres = sorted(GRUPOS_ALUMNOS.keys())

                for nombre in nombres:
                    lista_grupos.insert("end", nombre)

                if seleccionar in nombres:
                    indice = nombres.index(seleccionar)
                elif nombres:
                    indice = 0
                else:
                    actualizar_tabla()
                    return

                lista_grupos.selection_set(indice)
                lista_grupos.activate(indice)
                lista_grupos.see(indice)
                actualizar_tabla()

            def seleccionar_grupo(event=None):
                buscar_var.set("")
                actualizar_tabla()
                entrada_alumno.delete(0, "end")

            lista_grupos.bind("<<ListboxSelect>>", seleccionar_grupo)
            buscar_var.trace_add("write", lambda *args: actualizar_tabla())

            def crear_grupo():
                nombre = entrada_grupo.get().strip().upper()

                if not nombre:
                    messagebox.showwarning("Dato faltante", "Escribe el nombre del grupo.")
                    return

                if nombre in GRUPOS_ALUMNOS:
                    messagebox.showwarning("Grupo existente", "Ya existe un grupo con ese nombre.")
                    return

                GRUPOS_ALUMNOS[nombre] = []
                guardar_datos()
                entrada_grupo.delete(0, "end")
                actualizar_lista(nombre)
                messagebox.showinfo("Grupo creado", f"El grupo {nombre} se creó correctamente.")

            def eliminar_grupo():
                nombre = grupo_seleccionado()

                if nombre is None:
                    messagebox.showwarning("Sin selección", "Selecciona el grupo que deseas eliminar.")
                    return

                confirmar = messagebox.askyesno(
                    "Eliminar grupo",
                    f"¿Deseas eliminar el grupo {nombre}?\n\n"
                    "También se eliminará su lista de alumnos."
                )

                if confirmar:
                    del GRUPOS_ALUMNOS[nombre]
                    guardar_datos()
                    entrada_alumno.delete(0, "end")
                    actualizar_lista()

            def agregar_alumno():
                grupo = grupo_seleccionado()
                nombre = entrada_alumno.get().strip()

                if grupo is None:
                    messagebox.showwarning("Sin selección", "Primero selecciona un grupo.")
                    return

                if not nombre:
                    messagebox.showwarning("Dato faltante", "Escribe el nombre del alumno.")
                    return

                if any(alumno.lower() == nombre.lower() for alumno in GRUPOS_ALUMNOS[grupo]):
                    messagebox.showwarning("Alumno existente", "Ese alumno ya está registrado en este grupo.")
                    return

                GRUPOS_ALUMNOS[grupo].append(nombre)
                guardar_datos()
                entrada_alumno.delete(0, "end")
                actualizar_tabla()

            def editar_alumno():
                grupo = grupo_seleccionado()
                actual = nombre_seleccionado()
                nuevo_nombre = entrada_alumno.get().strip()

                if grupo is None:
                    messagebox.showwarning("Sin selección", "Selecciona un grupo.")
                    return

                if actual is None or actual not in GRUPOS_ALUMNOS[grupo]:
                    messagebox.showwarning("Sin selección", "Selecciona al alumno que deseas editar.")
                    return

                if not nuevo_nombre:
                    messagebox.showwarning("Dato faltante", "Escribe el nuevo nombre del alumno.")
                    return

                indice = GRUPOS_ALUMNOS[grupo].index(actual)

                if any(
                    i != indice and alumno.lower() == nuevo_nombre.lower()
                    for i, alumno in enumerate(GRUPOS_ALUMNOS[grupo])
                ):
                    messagebox.showwarning("Alumno existente", "Ya existe otro alumno con ese nombre en el grupo.")
                    return

                GRUPOS_ALUMNOS[grupo][indice] = nuevo_nombre
                guardar_datos()
                entrada_alumno.delete(0, "end")
                actualizar_tabla()

            def eliminar_alumno():
                grupo = grupo_seleccionado()
                nombre = nombre_seleccionado()

                if grupo is None:
                    messagebox.showwarning("Sin selección", "Selecciona un grupo.")
                    return

                if nombre is None or nombre not in GRUPOS_ALUMNOS[grupo]:
                    messagebox.showwarning("Sin selección", "Selecciona al alumno que deseas eliminar.")
                    return

                if messagebox.askyesno(
                    "Eliminar alumno",
                    f"¿Deseas eliminar a {nombre} del grupo {grupo}?"
                ):
                    GRUPOS_ALUMNOS[grupo].remove(nombre)
                    guardar_datos()
                    entrada_alumno.delete(0, "end")
                    actualizar_tabla()

            def cargar_nombre_alumno(event=None):
                nombre = nombre_seleccionado()
                if nombre is None:
                    return
                entrada_alumno.delete(0, "end")
                entrada_alumno.insert(0, nombre)

            tabla_alumnos.bind("<<TreeviewSelect>>", cargar_nombre_alumno)

            botones_grupos = tk.Frame(panel_grupos, bg=DOC_BLANCO)
            botones_grupos.pack(fill="x", padx=12, pady=(0, 14))

            tk.Button(
                botones_grupos, text="Crear grupo", command=crear_grupo,
                bg=DOC_AZUL, fg=DOC_BLANCO,
                activebackground=DOC_AZUL_OSCURO,
                activeforeground=DOC_BLANCO,
                font=("Arial", 9, "bold"), relief="flat",
                cursor="hand2", bd=0, pady=9
            ).pack(fill="x", pady=(0, 7))

            tk.Button(
                botones_grupos, text="Eliminar grupo", command=eliminar_grupo,
                bg="#FDE8E7", fg="#B42318",
                activebackground="#F9D2D0", activeforeground="#B42318",
                font=("Arial", 9, "bold"), relief="flat",
                cursor="hand2", bd=0, pady=9
            ).pack(fill="x")

            def cargar_excel_alumnos():
                if importar_alumnos_excel():
                    actualizar_lista(grupo_seleccionado())

            def imprimir_lista_grupo():
                grupo = grupo_seleccionado()
                if grupo is None:
                    messagebox.showwarning("Sin selección", "Selecciona un grupo.")
                    return
                imprimir_tabla(
                    f"Lista de alumnos · Grupo {grupo}", "",
                    ["N.º", "Nombre del alumno"],
                    [(n, a) for n, a in enumerate(GRUPOS_ALUMNOS[grupo], start=1)]
                )

            for texto_b, accion_b in (
                ("Carga masiva (Excel)", cargar_excel_alumnos),
                ("Plantilla de Excel", lambda: descargar_plantilla("alumnos")),
                ("Imprimir lista del grupo", imprimir_lista_grupo)
            ):
                tk.Button(
                    botones_grupos, text=texto_b, command=accion_b,
                    bg=DOC_AZUL_CLARO, fg=DOC_AZUL_OSCURO,
                    activebackground="#D4E3FF", activeforeground=DOC_AZUL_OSCURO,
                    font=("Arial", 9, "bold"), relief="flat",
                    cursor="hand2", bd=0, pady=9
                ).pack(fill="x", pady=(7, 0))

            botones_alumnos = tk.Frame(panel_alumnos, bg=DOC_BLANCO)
            botones_alumnos.pack(fill="x", padx=15, pady=(0, 15))

            tk.Button(
                botones_alumnos, text="Agregar alumno", command=agregar_alumno,
                bg=DOC_AZUL, fg=DOC_BLANCO,
                activebackground=DOC_AZUL_OSCURO,
                activeforeground=DOC_BLANCO,
                font=("Arial", 9, "bold"), relief="flat",
                cursor="hand2", bd=0, padx=10, pady=9
            ).pack(side="left", fill="x", expand=True, padx=(0, 4))

            tk.Button(
                botones_alumnos, text="Editar", command=editar_alumno,
                bg=DOC_VERDE_CLARO, fg=DOC_VERDE,
                activebackground="#C8F0DF", activeforeground=DOC_VERDE,
                font=("Arial", 9, "bold"), relief="flat",
                cursor="hand2", bd=0, padx=10, pady=9
            ).pack(side="left", fill="x", expand=True, padx=4)

            tk.Button(
                botones_alumnos, text="Eliminar", command=eliminar_alumno,
                bg="#FDE8E7", fg="#B42318",
                activebackground="#F9D2D0", activeforeground="#B42318",
                font=("Arial", 9, "bold"), relief="flat",
                cursor="hand2", bd=0, padx=10, pady=9
            ).pack(side="left", fill="x", expand=True, padx=(4, 0))

            actualizar_lista()


        def pantalla_historial():
            movimientos = [
                (h.get("fecha", ""), h.get("tipo", ""), h.get("detalle", ""),
                 h.get("grupo", "—"), h.get("quien", "—"))
                for h in reversed(DATOS["historial"])
            ]

            colores_tipo = {
                "Asistencia": (DOC_AZUL_CLARO, DOC_AZUL_OSCURO),
                "Justificante": (DOC_VERDE_CLARO, DOC_VERDE),
                "Incidencia": ("#FDE8E7", "#B42318"),
                "Carta compromiso": ("#FFF3DF", "#C9822B"),
                "Alerta": ("#FFE4E6", "#9F1239"),
                "Carga masiva": ("#EDE9FE", "#6D28D9")
            }

            limpiar_body(f"Historial - {len(movimientos)} movimientos")
            lienzo, contenido = crear_area_desplazable(body, DOC_FONDO)

            tk.Label(
                contenido, text="GESTIÓN ESCOLAR  /  REGISTRO",
                bg=DOC_FONDO, fg=DOC_AZUL,
                font=("Arial", 8, "bold")
            ).pack(anchor="w", padx=22, pady=(19, 5))

            tk.Label(
                contenido, text="Historial",
                bg=DOC_FONDO, fg=DOC_TEXTO,
                font=("Arial", 21, "bold")
            ).pack(anchor="w", padx=22)

            tk.Label(
                contenido,
                text="Consulta los movimientos recientes registrados en el plantel.",
                bg=DOC_FONDO, fg=DOC_GRIS, font=("Arial", 10),
                wraplength=650, justify="left"
            ).pack(anchor="w", padx=22, pady=(4, 15))

            banner = tk.Frame(contenido, bg=DOC_LATERAL)
            banner.pack(fill="x", padx=18, pady=(0, 15))
            banner.grid_columnconfigure(0, weight=1)

            texto_banner = tk.Frame(banner, bg=DOC_LATERAL)
            texto_banner.grid(row=0, column=0, sticky="w", padx=18, pady=17)

            tk.Label(
                texto_banner, text="REGISTRO DE ACTIVIDAD",
                bg=DOC_LATERAL, fg="#9DB9E0",
                font=("Arial", 8, "bold")
            ).pack(anchor="w")

            tk.Label(
                texto_banner, text="Movimientos del plantel",
                bg=DOC_LATERAL, fg=DOC_BLANCO,
                font=("Arial", 17, "bold")
            ).pack(anchor="w", pady=(4, 3))

            tk.Label(
                texto_banner,
                text="Asistencias, justificantes, incidencias y cartas.",
                bg=DOC_LATERAL, fg="#D0DCEC", font=("Arial", 9),
                wraplength=320, justify="left"
            ).pack(anchor="w")

            contador = tk.Frame(
                banner, bg=DOC_LATERAL_CLARO,
                highlightbackground="#3B5778", highlightthickness=1
            )
            contador.grid(row=0, column=1, padx=16, pady=14)

            tk.Label(
                contador, text=str(len(movimientos)),
                bg=DOC_LATERAL_CLARO, fg=DOC_BLANCO,
                font=("Arial", 23, "bold")
            ).pack(padx=20, pady=(10, 0))

            tk.Label(
                contador, text="MOVIMIENTOS",
                bg=DOC_LATERAL_CLARO, fg="#C5D5E8",
                font=("Arial", 8, "bold")
            ).pack(padx=12, pady=(0, 10))

            filtros = tk.Frame(
                contenido, bg=DOC_BLANCO,
                highlightbackground=DOC_BORDE, highlightthickness=1
            )
            filtros.pack(fill="x", padx=18, pady=(0, 15))

            interior = tk.Frame(filtros, bg=DOC_BLANCO)
            interior.pack(fill="x", padx=14, pady=14)
            for columna in range(4):
                interior.grid_columnconfigure(columna, weight=1, uniform="filtro")

            def pad_filtro(columna):
                return (0 if columna == 0 else 8, 0 if columna == 3 else 8)

            def etiqueta_filtro(texto, columna):
                tk.Label(
                    interior, text=texto.upper(), bg=DOC_BLANCO,
                    fg=DOC_GRIS, font=("Arial", 8, "bold"), padx=0
                ).grid(
                    row=0, column=columna, sticky="w",
                    padx=pad_filtro(columna), pady=(0, 5)
                )

            etiqueta_filtro("Buscar", 0)
            entrada_busqueda = tk.Entry(
                interior, font=("Arial", 10), bg="#F8FAFC", fg=DOC_TEXTO,
                relief="flat", highlightthickness=1,
                highlightbackground=DOC_BORDE, highlightcolor=DOC_AZUL,
                insertbackground=DOC_TEXTO
            )
            entrada_busqueda.grid(row=1, column=0, sticky="ew", padx=pad_filtro(0), ipady=8)
            entrada_busqueda.bind("<Return>", lambda e: pintar_filas())

            etiqueta_filtro("Tipo de movimiento", 1)
            combo_tipo = ttk.Combobox(
                interior, state="readonly", font=("Arial", 10),
                values=["Todos", "Asistencia", "Justificante",
                        "Incidencia", "Carta compromiso", "Alerta",
                        "Carga masiva"]
            )
            combo_tipo.grid(row=1, column=1, sticky="ew", padx=pad_filtro(1), ipady=5)
            combo_tipo.set("Todos")

            etiqueta_filtro("Desde", 2)
            desde_sel = SelectorFecha(
                interior, inicial=date.today() - timedelta(days=30),
                fuente=("Arial", 10), fondo="#F8FAFC", borde=DOC_BORDE,
                acento=DOC_AZUL, acento_claro=DOC_AZUL_CLARO,
                texto=DOC_TEXTO, suave=DOC_GRIS, ipady=8
            )
            desde_sel.grid(row=1, column=2, sticky="ew", padx=pad_filtro(2))

            etiqueta_filtro("Hasta", 3)
            hasta_sel = SelectorFecha(
                interior, fuente=("Arial", 10), fondo="#F8FAFC",
                borde=DOC_BORDE, acento=DOC_AZUL,
                acento_claro=DOC_AZUL_CLARO, texto=DOC_TEXTO,
                suave=DOC_GRIS, ipady=8
            )
            hasta_sel.grid(row=1, column=3, sticky="ew", padx=pad_filtro(3))

            botones_filtro = tk.Frame(interior, bg=DOC_BLANCO)
            botones_filtro.grid(row=2, column=0, columnspan=4, sticky="e", pady=(14, 0))

            tk.Button(
                botones_filtro, text="Imprimir",
                command=lambda: imprimir_historial(),
                bg=DOC_VERDE_CLARO, fg=DOC_VERDE,
                activebackground=DOC_VERDE_CLARO, activeforeground=DOC_VERDE,
                font=("Arial", 9, "bold"), relief="flat", bd=0,
                cursor="hand2", padx=16, pady=8
            ).pack(side="left", padx=(0, 8))

            tk.Button(
                botones_filtro, text="Exportar",
                command=lambda: exportar_historial(), bg=DOC_AZUL_CLARO,
                fg=DOC_AZUL_OSCURO, activebackground=DOC_AZUL_CLARO,
                activeforeground=DOC_AZUL_OSCURO, font=("Arial", 9, "bold"),
                relief="flat", bd=0, cursor="hand2", padx=16, pady=8
            ).pack(side="left", padx=(0, 8))

            tk.Button(
                botones_filtro, text="Filtrar", command=lambda: pintar_filas(),
                bg=DOC_AZUL, fg=DOC_BLANCO,
                activebackground=DOC_AZUL_OSCURO, activeforeground=DOC_BLANCO,
                font=("Arial", 9, "bold"), relief="flat", bd=0,
                cursor="hand2", padx=16, pady=8
            ).pack(side="left")

            zona_lista = tk.Frame(contenido, bg=DOC_FONDO)
            zona_lista.pack(fill="x", padx=18, pady=(0, 6))

            tk.Label(
                zona_lista, text="Actividad reciente",
                bg=DOC_FONDO, fg=DOC_TEXTO,
                font=("Arial", 12, "bold")
            ).pack(side="left")

            tk.Label(
                zona_lista, text="ÚLTIMOS 30 DÍAS",
                bg=DOC_AZUL_CLARO, fg=DOC_AZUL_OSCURO,
                font=("Arial", 8, "bold"), padx=8, pady=4
            ).pack(side="right")

            tabla = tk.Frame(contenido, bg=DOC_FONDO)
            tabla.pack(fill="x", padx=18, pady=(0, 10))

            def configurar_columnas(fila):
                fila.grid_columnconfigure(0, weight=0, minsize=95)
                fila.grid_columnconfigure(1, weight=0, minsize=135)
                fila.grid_columnconfigure(2, weight=5, minsize=160)
                fila.grid_columnconfigure(3, weight=0, minsize=60)
                fila.grid_columnconfigure(4, weight=2, minsize=110)

            cabecera = tk.Frame(tabla, bg="#E5ECF6")
            cabecera.pack(fill="x", pady=(0, 4))
            configurar_columnas(cabecera)

            for columna, texto in enumerate(
                ["FECHA", "TIPO", "DETALLE", "GRUPO", "REGISTRÓ"]
            ):
                tk.Label(
                    cabecera, text=texto, bg="#E5ECF6", fg=DOC_GRIS,
                    font=("Arial", 8, "bold"),
                    anchor="w" if columna in (0, 2, 4) else "center",
                    padx=10, pady=10
                ).grid(row=0, column=columna, sticky="nsew")

            filas_cont = tk.Frame(tabla, bg=DOC_FONDO)
            filas_cont.pack(fill="x")

            pie_historial = tk.Label(
                contenido, text="", bg=DOC_FONDO, fg=DOC_GRIS,
                font=("Arial", 8)
            )
            pie_historial.pack(anchor="w", padx=22, pady=(0, 15))

            COLUMNAS_HIST = ["Fecha", "Tipo", "Detalle", "Grupo", "Registró"]

            def filtradas():
                texto = normalizar_texto(entrada_busqueda.get().strip())
                tipo_sel = combo_tipo.get()
                desde = parse_fecha(desde_sel.get())
                hasta = parse_fecha(hasta_sel.get())
                resultado = []
                for m in movimientos:
                    f = parse_fecha(m[0])
                    if tipo_sel != "Todos" and m[1] != tipo_sel:
                        continue
                    if f and desde and f < desde:
                        continue
                    if f and hasta and f > hasta:
                        continue
                    if texto and texto not in normalizar_texto(" ".join(m)):
                        continue
                    resultado.append(m)
                return resultado

            def pintar_filas():
                for w in filas_cont.winfo_children():
                    w.destroy()
                visibles = filtradas()
                if not visibles:
                    tk.Label(
                        filas_cont, text="Sin movimientos para mostrar.",
                        bg=DOC_BLANCO, fg=DOC_GRIS, font=("Arial", 10),
                        highlightbackground=DOC_BORDE, highlightthickness=1,
                        pady=18
                    ).pack(fill="x", pady=2)
                for fecha, tipo, detalle, grupo, quien in visibles:
                    fila = tk.Frame(
                        filas_cont, bg=DOC_BLANCO,
                        highlightbackground=DOC_BORDE, highlightthickness=1
                    )
                    fila.pack(fill="x", pady=2)
                    configurar_columnas(fila)

                    tk.Label(
                        fila, text=fecha, bg=DOC_BLANCO, fg=DOC_GRIS,
                        font=("Arial", 9), anchor="w", padx=10
                    ).grid(row=0, column=0, sticky="nsew", pady=12)

                    fondo_chip, texto_chip = colores_tipo.get(tipo, (DOC_AZUL_CLARO, DOC_AZUL_OSCURO))
                    tk.Label(
                        fila, text=tipo, bg=fondo_chip, fg=texto_chip,
                        font=("Arial", 8, "bold"), padx=8, pady=4
                    ).grid(row=0, column=1, padx=6, pady=10)

                    tk.Label(
                        fila, text=detalle, bg=DOC_BLANCO, fg=DOC_TEXTO,
                        font=("Arial", 9, "bold"), anchor="w", padx=10,
                        wraplength=330, justify="left"
                    ).grid(row=0, column=2, sticky="nsew", pady=10)

                    tk.Label(
                        fila, text=grupo, bg=DOC_AZUL_CLARO, fg=DOC_AZUL_OSCURO,
                        font=("Arial", 8, "bold"), padx=5, pady=4
                    ).grid(row=0, column=3, padx=3, pady=10)

                    tk.Label(
                        fila, text=quien, bg=DOC_BLANCO, fg=DOC_GRIS,
                        font=("Arial", 8), anchor="w", padx=10,
                        wraplength=150, justify="left"
                    ).grid(row=0, column=4, sticky="nsew", pady=10)

                pie_historial.config(
                    text=f"Mostrando {len(visibles)} de {len(movimientos)} movimientos"
                )

            def exportar_historial():
                exportar_excel(COLUMNAS_HIST, filtradas(), "Historial")

            def imprimir_historial():
                imprimir_tabla(
                    "Historial de movimientos",
                    f"Del {desde_sel.get()} al {hasta_sel.get()}",
                    COLUMNAS_HIST, filtradas()
                )

            pintar_filas()


        def pantalla_diccionario():
            limpiar_body("Diccionario de datos")
            lienzo, contenido = crear_area_desplazable(body, DOC_FONDO)

            tk.Label(
                contenido, text="GESTIÓN ESCOLAR  /  CONSULTA",
                bg=DOC_FONDO, fg=DOC_AZUL, font=("Arial", 8, "bold")
            ).pack(anchor="w", padx=22, pady=(19, 5))

            tk.Label(
                contenido, text="Diccionario de datos",
                bg=DOC_FONDO, fg=DOC_TEXTO, font=("Arial", 21, "bold")
            ).pack(anchor="w", padx=22)

            tk.Label(
                contenido,
                text="Selecciona el idioma que deseas consultar.",
                bg=DOC_FONDO, fg=DOC_GRIS, font=("Arial", 10)
            ).pack(anchor="w", padx=22, pady=(4, 15))

            barra_idioma = tk.Frame(contenido, bg=DOC_FONDO)
            barra_idioma.pack(anchor="w", padx=22, pady=(0, 12))
            visor_frame = tk.Frame(contenido, bg=DOC_FONDO)
            visor_frame.pack(fill="x", padx=18, pady=(0, 15))

            def mostrar_diccionario(idioma):
                for widget in visor_frame.winfo_children():
                    widget.destroy()
                VisorPDF(
                    visor_frame, fondo=DOC_FONDO, tarjeta=DOC_BLANCO,
                    borde=DOC_BORDE, acento=DOC_AZUL,
                    acento_oscuro=DOC_AZUL_OSCURO,
                    acento_claro=DOC_AZUL_CLARO, texto=DOC_TEXTO,
                    suave=DOC_GRIS, idioma=idioma
                ).pack(fill="x")

            def boton_idioma(texto, idioma):
                return tk.Button(
                    barra_idioma, text=texto,
                    command=lambda: mostrar_diccionario(idioma),
                    bg=DOC_AZUL, fg=DOC_BLANCO,
                    activebackground=DOC_AZUL_OSCURO,
                    activeforeground=DOC_BLANCO,
                    font=("Arial", 10, "bold"), relief="flat",
                    bd=0, cursor="hand2", padx=22, pady=9
                )

            boton_idioma("Español", "espanol").pack(side="left", padx=(0, 10))
            boton_idioma("English", "ingles").pack(side="left")
            mostrar_diccionario("espanol")


        tk.Label(
            sidebar, text="Plantel Educativo",
            font=("Arial", 11, "bold"), bg=LATERAL,
            fg=BLANCO, anchor="w"
        ).pack(pady=(20, 2), padx=15, anchor="w")

        tk.Label(
            sidebar, text="Gestión Escolar",
            font=("Arial", 8), bg=LATERAL,
            fg="#8CA3C7", anchor="w"
        ).pack(padx=15, anchor="w", pady=(0, 20))

        opciones = [
            ("Inicio", pantalla_inicio),
            ("Docentes", pantalla_docentes),
            ("Asistencias", pantalla_asistencias),
            ("Justificantes", pantalla_justificantes),
            ("Alertas", pantalla_alertas),
            ("Cartas compromiso", pantalla_cartas),
            ("Administrar grupos", pantalla_grupos),
            ("Historial", pantalla_historial),
            ("Diccionario Inglés–Español", pantalla_diccionario),
            ("Mi perfil", pantalla_perfil)
        ]

        for nombre, funcion in opciones:
            tk.Button(
                sidebar, text=nombre, bg=LATERAL, fg=BLANCO,
                font=("Arial", 11, "bold"), relief="flat", bd=0,
                anchor="w", padx=15, pady=13, cursor="hand2",
                activebackground=SEL, activeforeground=BLANCO,
                command=funcion
            ).pack(fill="x", padx=8, pady=1)

        tk.Button(
            sidebar,
            text="Cerrar sesión",
            command=cerrar_panel_director,
            bg="#D94F54",
            fg=BLANCO,
            activebackground="#B9383E",
            activeforeground=BLANCO,
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            pady=11
        ).pack(side="bottom", fill="x", padx=12, pady=18)

        pantalla_inicio()

    def cerrar_panel_director():
        if messagebox.askyesno("Cerrar sesión", "¿Deseas volver al inicio de sesión?"):
            root.unbind_all("<MouseWheel>")
            root.unbind_all("<Button-4>")
            root.unbind_all("<Button-5>")
            root.destroy()
            ventana.deiconify()
            ventana.state("zoomed")
            entrada_usuario.delete(0, tk.END)
            entrada_contrasena.delete(0, tk.END)
            entrada_codigo.delete(0, tk.END)
            var_codigo.set(False)
            mostrar_codigo()
            entrada_usuario.focus_set()

    crear_app()
    root.protocol("WM_DELETE_WINDOW", cerrar_panel_director)


def abrir_panel_maestro(panel, usuario):
    panel.title("Sistema de Gestión Escolar - Panel docente")
    panel.minsize(620, 430)
    try:
        panel.state("zoomed")
    except tk.TclError:
        panel.geometry("1100x700")

    FONDO = "#F3F6FA"
    BLANCO = "#FFFFFF"
    MARINO = "#172B4D"
    MARINO_CLARO = "#243F66"
    AZUL = "#356AE6"
    AZUL_HOVER = "#2857C5"
    AZUL_SUAVE = "#EAF0FF"
    VERDE = "#168568"
    VERDE_SUAVE = "#E5F5EF"
    ROJO = "#E71B21"
    ROJO_SUAVE = "#FCEBEC"
    NARANJA = "#C9822B"
    NARANJA_SUAVE = "#F8FC05"
    TEXTO = "#000000"
    SECUNDARIO = "#718096"
    BORDE = "#E2E8F0"
    CAMPO = "#F8FAFC"
    VERDE1 = "#1EFF00"

    REGISTRO_DOCENTE = buscar_docente(usuario) or {}
    NOMBRE_MAESTRO = REGISTRO_DOCENTE.get("nombre") or usuario or "Docente"
    GRUPO_MAESTRO = REGISTRO_DOCENTE.get("grado") or "Sin asignar"
    if GRUPO_MAESTRO == "—":
        GRUPO_MAESTRO = "Sin asignar"
    PLANTEL = "Primaria Nezahualcóyotl"

    ALUMNOS = []

    def lista_alumnos():
        if GRUPO_MAESTRO in DATOS["grupos"]:
            return list(DATOS["grupos"][GRUPO_MAESTRO])
        return todos_alumnos()

    area_contenido = None
    lienzo_contenido = None
    botones_menu = {}

    def configurar_estilos():
        estilo = ttk.Style()
        estilo.theme_use("clam")

        estilo.configure(
            "Tabla.Treeview",
            background=BLANCO,
            foreground=TEXTO,
            fieldbackground=BLANCO,
            rowheight=38,
            borderwidth=0,
            font=("Segoe UI", 10)
        )

        estilo.configure(
            "Tabla.Treeview.Heading",
            background="#EDF2F8",
            foreground=MARINO,
            font=("Segoe UI", 10, "bold"),
            padding=(12, 12),
            relief="flat"
        )

        estilo.map(
            "Tabla.Treeview",
            background=[("selected", AZUL_SUAVE)],
            foreground=[("selected", MARINO)]
        )

        estilo.configure(
            "Campo.TCombobox",
            padding=9,
            font=("Segoe UI", 10)
        )

        estilo.map(
            "Campo.TCombobox",
            fieldbackground=[("readonly", CAMPO)],
            selectbackground=[("readonly", CAMPO)],
            selectforeground=[("readonly", TEXTO)]
        )

    root = panel
    root.title("Sistema de Gestión Escolar")
    root.geometry("1250x780")
    root.minsize(1000, 650)
    root.configure(bg=FONDO)
    root.state("zoomed")

    configurar_estilos()

    def limpiar_contenido():
        for widget in area_contenido.winfo_children():
            widget.destroy()

    def boton_padre(parent, texto, comando, color=AZUL, ancho=None):
        boton = tk.Button(
            parent,
            text=texto,
            command=comando,
            bg=AZUL,
            fg=BLANCO,
            activebackground=AZUL_HOVER,
            activeforeground=BLANCO,
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=18,
            pady=11
        )

        if ancho:
            boton.config(width=ancho)

        return boton

    def tarjeta(parent, padding=20):
        return tk.Frame(
            parent,
            bg=BLANCO,
            padx=padding,
            pady=padding,
            highlightbackground=BORDE,
            highlightthickness=1
        )

    def etiqueta(parent, texto, tamano=10, color=TEXTO, negrita=False):
        return tk.Label(
            parent,
            text=texto,
            bg=parent.cget("bg"),
            fg=color,
            font=("Segoe UI", tamano, "bold" if negrita else "normal"),
            anchor="w"
        )

    def crear_entrada(parent, ancho=35):
        return tk.Entry(
            parent,
            width=ancho,
            font=("Segoe UI", 10),
            bg=CAMPO,
            fg=TEXTO,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDE,
            highlightcolor=AZUL,
            insertbackground=TEXTO
        )

    def crear_combo(parent, valores, ancho=28):
        return ttk.Combobox(
            parent,
            values=valores,
            width=ancho,
            state="readonly",
            style="Campo.TCombobox"
        )

    def encabezado(titulo, descripcion):
        limpiar_contenido()

        zona_titulo = tk.Frame(area_contenido, bg=FONDO)
        zona_titulo.pack(fill="x", pady=(0, 22))

        tk.Label(
            zona_titulo,
            text=titulo,
            bg=FONDO,
            fg=MARINO,
            font=("Segoe UI", 23, "bold"),
            anchor="w"
        ).pack(fill="x")

        tk.Label(
            zona_titulo,
            text=descripcion,
            bg=FONDO,
            fg=SECUNDARIO,
            font=("Segoe UI", 10),
            anchor="w"
        ).pack(fill="x", pady=(5, 0))

    def separador(parent):
        tk.Frame(parent, bg=BORDE, height=1).pack(fill="x", pady=15)

    def actualizar_menu(seleccionado):
        for nombre, boton in botones_menu.items():
            if nombre == seleccionado:
                boton.config(
                    bg=MARINO_CLARO,
                    fg=BLANCO,
                    font=("Segoe UI", 10, "bold")
                )
            else:
                boton.config(
                    bg=MARINO,
                    fg="#C8D3E2",
                    font=("Segoe UI", 10)
                )

    def abrir_pantalla(nombre, funcion):
        actualizar_menu(nombre)
        ALUMNOS[:] = lista_alumnos()
        if lienzo_contenido is not None:
            lienzo_contenido.yview_moveto(0)
        funcion()

    def contar_asistencias(fecha):
        estados = [
            DATOS["asistencias"].get(fecha, {}).get(alumno, "")
            for alumno in ALUMNOS
        ]
        presentes = estados.count("Asistió")
        retardos = estados.count("Retardo")
        faltas = estados.count("Faltó")
        pendientes = len(ALUMNOS) - presentes - retardos - faltas
        return presentes, retardos, faltas, pendientes

    def crear_indicador(parent, titulo, valor, color, detalle):
        cuadro = tk.Frame(
            parent,
            bg=BLANCO,
            highlightbackground=BORDE,
            highlightthickness=1,
            padx=17,
            pady=17
        )
        cuadro.pack(side="left", fill="both", expand=True, padx=(0, 12))

        tk.Frame(cuadro, bg=color, height=4).pack(fill="x", pady=(0, 15))

        tk.Label(
            cuadro, text=titulo.upper(), bg=BLANCO,
            fg=SECUNDARIO, font=("Segoe UI", 9, "bold")
        ).pack(anchor="w")

        tk.Label(
            cuadro, text=str(valor), bg=BLANCO,
            fg=MARINO, font=("Segoe UI", 25, "bold")
        ).pack(anchor="w", pady=(6, 2))

        tk.Label(
            cuadro, text=detalle, bg=BLANCO,
            fg=SECUNDARIO, font=("Segoe UI", 9)
        ).pack(anchor="w")

        return cuadro

    def pantalla_inicio():
        encabezado(
            "Panel principal",
            "Resumen de actividades y acceso a las funciones escolares."
        )

        fecha_hoy = date.today().strftime("%d/%m/%Y")
        presentes, retardos, faltas, pendientes = contar_asistencias(fecha_hoy)

        bienvenida = tk.Frame(
            area_contenido,
            bg=MARINO,
            padx=25,
            pady=23
        )
        bienvenida.pack(fill="x", pady=(0, 20))

        tk.Label(
            bienvenida,
            text="SISTEMA DE GESTIÓN ESCOLAR",
            bg=MARINO,
            fg="#AFC7FF",
            font=("Segoe UI", 9, "bold")
        ).pack(anchor="w")

        tk.Label(
            bienvenida,
            text=f"Bienvenido, {NOMBRE_MAESTRO}",
            bg=MARINO,
            fg=BLANCO,
            font=("Segoe UI", 19, "bold")
        ).pack(anchor="w", pady=(7, 4))

        tk.Label(
            bienvenida,
            text=f"{PLANTEL}  |  Grupo {GRUPO_MAESTRO}  |  {fecha_hoy}",
            bg=MARINO,
            fg="#D2DCEC",
            font=("Segoe UI", 10)
        ).pack(anchor="w")

        indicadores = tk.Frame(area_contenido, bg=FONDO)
        indicadores.pack(fill="x", pady=(0, 20))

        crear_indicador(
            indicadores, "Alumnos", len(ALUMNOS), AZUL,
            "Alumnos del grupo"
        )

        crear_indicador(
            indicadores, "Asistieron", presentes, VERDE,
            "Registro de hoy"
        )

        crear_indicador(
            indicadores, "Faltaron", faltas, ROJO,
            "Registro de hoy"
        )
        crear_indicador(
            indicadores, "Llegaron tarde", retardos, AMARILLO,
            "Cuentan como falta"
        )
        crear_indicador(
            indicadores, "Pendientes", pendientes, NARANJA,
            "Sin registrar hoy"
        )
        crear_indicador(
            indicadores, "En alerta", len(alumnos_en_alerta(ALUMNOS)), ROJO,
            f"{UMBRAL_ALERTA}+ faltas acumuladas"
        )

        accesos = tarjeta(area_contenido, 22)
        accesos.pack(fill="x")

        tk.Label(
            accesos,
            text="Accesos rápidos",
            bg=BLANCO,
            fg=MARINO,
            font=("Segoe UI", 14, "bold")
        ).pack(anchor="w")

        tk.Label(
            accesos,
            text="Selecciona una función para continuar.",
            bg=BLANCO,
            fg=SECUNDARIO,
            font=("Segoe UI", 10)
        ).pack(anchor="w", pady=(4, 17))

        fila = tk.Frame(accesos, bg=BLANCO)
        fila.pack(fill="x")

        boton_padre(
            fila, "Registrar asistencia",
            lambda: abrir_pantalla("Asistencias", pantalla_asistencias)
        ).pack(side="left", padx=(0, 10))

        boton_padre(
            fila, "Generar justificante",
            lambda: abrir_pantalla("Justificantes", pantalla_justificantes)
        ).pack(side="left", padx=(0, 10))

        boton_padre(
            fila, "Crear incidencia",
            lambda: abrir_pantalla("Incidencias", pantalla_incidencias)
        ).pack(side="left", padx=(0, 10))

        boton_padre(
            fila, "Ver alertas",
            lambda: abrir_pantalla("Alertas", pantalla_alertas)
        ).pack(side="left")

    def pantalla_asistencias():
        encabezado(
            "Control de asistencias",
            f"Registra la asistencia diaria del grupo {GRUPO_MAESTRO}."
        )

        fecha_hoy = date.today().strftime("%d/%m/%Y")
        AMARILLO_TEXTO = "#7A5C00"

        superior = tarjeta(area_contenido, 16)
        superior.pack(fill="x", pady=(0, 16))

        tk.Label(
            superior, text=f"Grupo: {GRUPO_MAESTRO}", bg=BLANCO,
            fg=MARINO, font=("Segoe UI", 11, "bold")
        ).pack(side="left")

        tk.Label(
            superior, text=f"Fecha de registro: {fecha_hoy}", bg=BLANCO,
            fg=SECUNDARIO, font=("Segoe UI", 10)
        ).pack(side="right")

        panel_asist = tarjeta(area_contenido, 16)
        panel_asist.pack(fill="both", expand=True)

        tk.Label(
            panel_asist, text="Lista de alumnos", bg=BLANCO,
            fg=MARINO, font=("Segoe UI", 14, "bold")
        ).pack(anchor="w")

        tk.Label(
            panel_asist,
            text="Selecciona una opción para cada alumno. Un retardo cuenta como "
                 f"falta; con {UMBRAL_ALERTA} faltas se activa una alerta.",
            bg=BLANCO, fg=SECUNDARIO, font=("Segoe UI", 10)
        ).pack(anchor="w", pady=(4, 15))

        tabla_frame = tk.Frame(panel_asist, bg=BLANCO)
        tabla_frame.pack(fill="both", expand=True)

        tabla_frame.columnconfigure(0, weight=3)
        for col in (1, 2, 3):
            tabla_frame.columnconfigure(col, weight=1, uniform="estado")

        for columna, texto in enumerate(
            ["Nombre del alumno", "Asistió", "Retardo", "Faltó"]
        ):
            tk.Label(
                tabla_frame, text=texto, bg="#EDF2F8", fg=MARINO,
                font=("Segoe UI", 10, "bold"), pady=12, padx=10,
                anchor="w" if columna == 0 else "center"
            ).grid(row=0, column=columna, sticky="nsew", padx=2, pady=2)

        botones_alumnos = {}
        etiquetas_nombre = {}

        COLORES = {
            "Asistió": (VERDE, BLANCO, VERDE_SUAVE, VERDE),
            "Retardo": (AMARILLO, AMARILLO_TEXTO, AMARILLO_CLARO, AMARILLO_TEXTO),
            "Faltó":   (ROJO, BLANCO, ROJO_SUAVE, ROJO),
        }

        def actualizar_botones(alumno):
            estado = DATOS["asistencias"].get(fecha_hoy, {}).get(alumno, "")
            total_f = faltas_acumuladas(alumno)
            etiqueta_n = etiquetas_nombre.get(alumno)
            if etiqueta_n is not None:
                sufijo = ""
                if total_f:
                    sufijo = f"   ({total_f} falta{'s' if total_f != 1 else ''})"
                if total_f >= UMBRAL_ALERTA:
                    sufijo += "  ⚠ ALERTA"
                etiqueta_n.config(
                    text=alumno + sufijo,
                    fg=ROJO if total_f >= UMBRAL_ALERTA else TEXTO
                )
            for nombre_estado, boton in zip(
                ("Asistió", "Retardo", "Faltó"), botones_alumnos[alumno]
            ):
                activo_bg, activo_fg, suave_bg, suave_fg = COLORES[nombre_estado]
                if estado == nombre_estado:
                    boton.config(bg=activo_bg, fg=activo_fg)
                else:
                    boton.config(bg=suave_bg, fg=suave_fg)

        def cambiar_estado(alumno, estado):
            DATOS["asistencias"].setdefault(fecha_hoy, {})[alumno] = estado
            guardar_datos()
            registrar_historial_unico(
                "Asistencia", f"Asistencia de {GRUPO_MAESTRO} registrada",
                GRUPO_MAESTRO, NOMBRE_MAESTRO
            )
            actualizar_botones(alumno)
            actualizar_resumen()
            revisar_alerta(alumno, NOMBRE_MAESTRO)

        def crear_boton_estado(texto, estado, alumno, fila, columna):
            activo_bg, activo_fg, suave_bg, suave_fg = COLORES[estado]
            boton = tk.Button(
                tabla_frame, text=texto,
                command=lambda: cambiar_estado(alumno, estado),
                bg=suave_bg, fg=suave_fg,
                activebackground=activo_bg, activeforeground=activo_fg,
                font=("Segoe UI", 9, "bold"),
                relief="flat", bd=0, cursor="hand2",
                width=12, pady=8
            )
            boton.grid(row=fila, column=columna, sticky="ew", padx=5, pady=4)
            return boton

        if not ALUMNOS:
            tk.Label(
                tabla_frame,
                text="No hay alumnos registrados. La dirección debe cargarlos "
                     "(carga masiva en Excel).",
                bg=BLANCO, fg=SECUNDARIO, font=("Segoe UI", 10), pady=20
            ).grid(row=1, column=0, columnspan=4, sticky="ew")

        for fila, alumno in enumerate(ALUMNOS, start=1):
            fondo_fila = BLANCO if fila % 2 else "#F8FAFC"

            etiquetas_nombre[alumno] = tk.Label(
                tabla_frame, text=alumno, bg=fondo_fila, fg=TEXTO,
                font=("Segoe UI", 10), anchor="w", padx=10, pady=10
            )
            etiquetas_nombre[alumno].grid(
                row=fila, column=0, sticky="nsew", padx=2, pady=2
            )

            botones_alumnos[alumno] = (
                crear_boton_estado("✓  Asistió", "Asistió", alumno, fila, 1),
                crear_boton_estado("◷  Retardo", "Retardo", alumno, fila, 2),
                crear_boton_estado("✕  Faltó", "Faltó", alumno, fila, 3),
            )
            actualizar_botones(alumno)

        resumen = tk.Frame(panel_asist, bg=BLANCO)
        resumen.pack(fill="x", pady=(16, 0))

        resumen_texto = tk.Label(
            resumen, text="", bg=BLANCO, fg=SECUNDARIO,
            font=("Segoe UI", 10)
        )
        resumen_texto.pack(side="left")

        def actualizar_resumen():
            presentes, retardos, faltas, pendientes = contar_asistencias(fecha_hoy)
            resumen_texto.config(
                text=f"Asistieron: {presentes}   |   "
                     f"Retardos: {retardos}   |   "
                     f"Faltaron: {faltas}   |   "
                     f"Pendientes: {pendientes}"
            )

        def mostrar_resumen():
            presentes, retardos, faltas, pendientes = contar_asistencias(fecha_hoy)
            messagebox.showinfo(
                "Resumen de asistencia",
                f"Plantel: {PLANTEL}\n"
                f"Grupo: {GRUPO_MAESTRO}\n"
                f"Fecha: {fecha_hoy}\n\n"
                f"Asistieron: {presentes}\n"
                f"Llegaron tarde: {retardos}\n"
                f"Faltaron: {faltas}\n"
                f"Sin registrar: {pendientes}"
            )

        def imprimir_asistencia():
            estados = DATOS["asistencias"].get(fecha_hoy, {})
            imprimir_tabla(
                f"Lista de asistencia · Grupo {GRUPO_MAESTRO}",
                f"Fecha: {fecha_hoy}  ·  Docente: {NOMBRE_MAESTRO}",
                ["Alumno", "Asistencia de hoy", "Faltas acumuladas"],
                [(a, estados.get(a, "Sin registrar"), faltas_acumuladas(a))
                 for a in ALUMNOS]
            )

        boton_padre(resumen, "Ver resumen", mostrar_resumen).pack(side="right")
        boton_padre(
            resumen, "Imprimir asistencia", imprimir_asistencia
        ).pack(side="right", padx=(0, 10))

        actualizar_resumen()

    def pantalla_justificantes():
        encabezado(
            "Generar justificante",
            "Registra y organiza las justificaciones de inasistencia."
        )

        GAP = 12
        FONDO_VACIO = "#F1F5FF"
        BORDE_VACIO = "#B9CBF5"

        panel_just = tarjeta(area_contenido, 24)
        panel_just.pack(fill="x")
        panel_just.columnconfigure(0, weight=1, uniform="col")
        panel_just.columnconfigure(1, weight=1, uniform="col")

        def pad(col):
            return (0, GAP) if col == 0 else (GAP, 0)

        def etiqueta_campo(texto, fila, col):
            tk.Label(
                panel_just, text=texto.upper(), bg=BLANCO, fg=SECUNDARIO,
                font=("Segoe UI", 8, "bold"), anchor="w", padx=0, bd=0
            ).grid(row=fila, column=col, sticky="w", padx=pad(col), pady=(0, 6))

        tk.Label(
            panel_just, text="Información del justificante", bg=BLANCO,
            fg=MARINO, font=("Segoe UI", 14, "bold"), anchor="w"
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        tk.Label(
            panel_just,
            text="Completa los datos de la ausencia y adjunta la evidencia.",
            bg=BLANCO, fg=SECUNDARIO, font=("Segoe UI", 9), anchor="w"
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 14))

        tk.Frame(panel_just, bg=BORDE, height=1).grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=(0, 18)
        )

        etiqueta_campo("Alumno", 3, 0)
        alumno_combo = BuscadorAlumno(
            panel_just, ALUMNOS, fuente=("Segoe UI", 10), fondo=CAMPO,
            borde=BORDE, acento=AZUL, acento_claro=AZUL_SUAVE,
            texto=TEXTO, suave=SECUNDARIO, ipady=8
        )
        alumno_combo.grid(row=4, column=0, sticky="ew", padx=pad(0), pady=(0, 18))

        etiqueta_campo("Grupo", 3, 1)
        grupo = crear_entrada(panel_just, 32)
        grupo.grid(row=4, column=1, sticky="ew", padx=pad(1), pady=(0, 18), ipady=8)
        grupo.insert(0, GRUPO_MAESTRO)
        grupo.config(
            state="readonly", readonlybackground="#EEF2F7", fg=SECUNDARIO
        )

        etiqueta_campo("Fecha de la ausencia", 5, 0)
        fecha_entry = SelectorFecha(
            panel_just, fuente=("Segoe UI", 10), fondo=CAMPO, borde=BORDE,
            acento=AZUL, acento_claro=AZUL_SUAVE, texto=TEXTO,
            suave=SECUNDARIO, ipady=8
        )
        fecha_entry.grid(row=6, column=0, sticky="ew", padx=pad(0), pady=(0, 18))

        etiqueta_campo("Tipo de justificante", 5, 1)
        tipo_var = tk.StringVar(value="Enfermedad")
        tipo_frame = tk.Frame(panel_just, bg=BLANCO)
        tipo_frame.grid(row=6, column=1, sticky="ew", padx=pad(1), pady=(0, 18))

        for i, tipo in enumerate(["Enfermedad", "Familiar", "Otro"]):
            tipo_frame.columnconfigure(i, weight=1, uniform="tipo")
            tk.Radiobutton(
                tipo_frame, text=tipo, variable=tipo_var, value=tipo,
                indicatoron=0, bg=CAMPO, fg=TEXTO,
                selectcolor=AZUL_SUAVE, activebackground=AZUL_SUAVE,
                activeforeground=AZUL, font=("Segoe UI", 10),
                relief="flat", bd=0, cursor="hand2",
                highlightthickness=1, highlightbackground=BORDE,
                highlightcolor=AZUL, pady=8
            ).grid(
                row=0, column=i, sticky="ew",
                padx=(0 if i == 0 else 3, 0 if i == 2 else 3)
            )

        etiqueta_campo("Motivo del justificante", 7, 0)
        etiqueta_campo("Evidencia (imagen)", 7, 1)

        motivo = tk.Text(
            panel_just,
            height=6,
            font=("Segoe UI", 10),
            bg=CAMPO,
            fg=TEXTO,
            relief="flat",
            bd=0,
            wrap="word",
            padx=12,
            pady=10,
            highlightthickness=1,
            highlightbackground=BORDE,
            highlightcolor=AZUL,
            insertbackground=TEXTO
        )
        motivo.grid(row=8, column=0, sticky="nsew", padx=pad(0), pady=(0, 20))

        caja_imagen = tk.Frame(
            panel_just, bg=FONDO_VACIO,
            highlightbackground=BORDE_VACIO, highlightthickness=1
        )
        caja_imagen.grid(row=8, column=1, sticky="nsew", padx=pad(1), pady=(0, 20))

        centro = tk.Frame(caja_imagen, bg=FONDO_VACIO)
        centro.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(
            centro, text="IMAGEN", bg=FONDO_VACIO, fg=AZUL,
            font=("Segoe UI", 14, "bold")
        ).pack()

        tk.Label(
            centro, text="La evidencia se mostrará aquí", bg=FONDO_VACIO,
            fg=SECUNDARIO, font=("Segoe UI", 9)
        ).pack(pady=(3, 0))

        tk.Frame(panel_just, bg=BORDE, height=1).grid(
            row=9, column=0, columnspan=2, sticky="ew", pady=(0, 18)
        )

        def limpiar():
            alumno_combo.set("")
            fecha_entry.set(date.today())
            tipo_var.set("Enfermedad")
            motivo.delete("1.0", "end")

        def registrar():
            alumno = alumno_combo.get()
            fecha = fecha_entry.get().strip()
            descripcion = motivo.get("1.0", "end").strip()

            if alumno not in ALUMNOS:
                messagebox.showwarning("Dato faltante", "Busca y selecciona un alumno de la lista.")
                return

            if not fecha or not descripcion:
                messagebox.showwarning(
                    "Dato faltante",
                    "Escribe la fecha y el motivo del justificante."
                )
                return

            reg = guardar_justificante(
                alumno, fecha, tipo_var.get(), descripcion, NOMBRE_MAESTRO
            )

            messagebox.showinfo(
                "Registro exitoso",
                f"El justificante de {alumno} se registró correctamente."
            )
            if messagebox.askyesno(
                "Imprimir justificante",
                "¿Deseas imprimir el justificante ahora?"
            ):
                imprimir_justificante(reg)
            limpiar()

        acciones = tk.Frame(panel_just, bg=BLANCO)
        acciones.grid(row=10, column=0, columnspan=2, sticky="e")

        tk.Button(
            acciones, text="Limpiar", command=limpiar,
            bg=CAMPO, fg=TEXTO, activebackground=BORDE,
            activeforeground=TEXTO, font=("Segoe UI", 10, "bold"),
            relief="flat", bd=0, cursor="hand2", padx=18, pady=11,
            highlightthickness=1, highlightbackground=BORDE
        ).pack(side="left", padx=(0, 10))

        boton_padre(
            acciones, "Guardar justificante", registrar
        ).pack(side="left")

        boton_padre(
            acciones, "Imprimir registrados",
            lambda: imprimir_registros("justificantes", GRUPO_MAESTRO)
        ).pack(side="left", padx=(10, 0))

    def pantalla_incidencias():
        encabezado(
            "Registro de incidencias",
            "Documenta situaciones académicas, de conducta u otros incidentes."
        )

        GAP = 12

        panel_inc = tarjeta(area_contenido, 24)
        panel_inc.pack(fill="x")
        panel_inc.columnconfigure(0, weight=1, uniform="col")
        panel_inc.columnconfigure(1, weight=1, uniform="col")

        def pad(col):
            return (0, GAP) if col == 0 else (GAP, 0)

        def etiqueta_campo(texto, fila, col, ancho=1):
            tk.Label(
                panel_inc, text=texto.upper(), bg=BLANCO, fg=SECUNDARIO,
                font=("Segoe UI", 8, "bold"), anchor="w", padx=0, bd=0
            ).grid(
                row=fila, column=col, columnspan=ancho, sticky="w",
                padx=pad(col) if ancho == 1 else 0, pady=(0, 6)
            )

        tk.Label(
            panel_inc, text="Información de la incidencia", bg=BLANCO,
            fg=MARINO, font=("Segoe UI", 14, "bold"), anchor="w"
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        tk.Label(
            panel_inc,
            text="Completa los datos del alumno y describe lo ocurrido.",
            bg=BLANCO, fg=SECUNDARIO, font=("Segoe UI", 9), anchor="w"
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 14))

        tk.Frame(panel_inc, bg=BORDE, height=1).grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=(0, 18)
        )

        etiqueta_campo("Alumno", 3, 0)
        alumno_combo = BuscadorAlumno(
            panel_inc, ALUMNOS, fuente=("Segoe UI", 10), fondo=CAMPO,
            borde=BORDE, acento=AZUL, acento_claro=AZUL_SUAVE,
            texto=TEXTO, suave=SECUNDARIO, ipady=8
        )
        alumno_combo.grid(row=4, column=0, sticky="ew", padx=pad(0), pady=(0, 18))

        etiqueta_campo("Grupo", 3, 1)
        grupo = crear_entrada(panel_inc, 32)
        grupo.grid(row=4, column=1, sticky="ew", padx=pad(1), pady=(0, 18), ipady=8)
        grupo.insert(0, GRUPO_MAESTRO)
        grupo.config(
            state="readonly", readonlybackground="#EEF2F7", fg=SECUNDARIO
        )

        etiqueta_campo("Fecha de la incidencia", 5, 0)
        fecha_entry = SelectorFecha(
            panel_inc, fuente=("Segoe UI", 10), fondo=CAMPO, borde=BORDE,
            acento=AZUL, acento_claro=AZUL_SUAVE, texto=TEXTO,
            suave=SECUNDARIO, ipady=8
        )
        fecha_entry.grid(row=6, column=0, sticky="ew", padx=pad(0), pady=(0, 18))

        etiqueta_campo("Tipo de incidencia", 5, 1)
        tipo_combo = crear_combo(
            panel_inc, ["Conducta", "Académico", "Incidente", "Otro"], 32
        )
        tipo_combo.grid(row=6, column=1, sticky="ew", padx=pad(1), pady=(0, 18))
        tipo_combo.set("Selecciona un tipo")

        etiqueta_campo("Prioridad", 7, 0, 2)
        prioridad_var = tk.StringVar(value="Media")
        prioridad_frame = tk.Frame(panel_inc, bg=BLANCO)
        prioridad_frame.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(0, 18))

        colores_prioridad = [
            ("Baja", VERDE1),
            ("Media", NARANJA_SUAVE),
            ("Alta", ROJO)
        ]
        for i, (nombre_p, color_p) in enumerate(colores_prioridad):
            prioridad_frame.columnconfigure(i, weight=1, uniform="prio")
            tk.Radiobutton(
                prioridad_frame, text=nombre_p, variable=prioridad_var,
                value=nombre_p, indicatoron=0, bg=CAMPO, fg=TEXTO,
                selectcolor=color_p, activebackground=color_p,
                activeforeground=TEXTO, font=("Segoe UI", 10),
                relief="flat", bd=0, cursor="hand2",
                highlightthickness=1, highlightbackground=BORDE,
                highlightcolor=AZUL, pady=8
            ).grid(
                row=0, column=i, sticky="ew",
                padx=(0 if i == 0 else 3, 0 if i == 2 else 3)
            )

        etiqueta_campo("Descripción de la incidencia", 9, 0, 2)
        motivo = tk.Text(
            panel_inc,
            height=6,
            font=("Segoe UI", 10),
            bg=CAMPO,
            fg=TEXTO,
            relief="flat",
            bd=0,
            wrap="word",
            padx=12,
            pady=10,
            highlightthickness=1,
            highlightbackground=BORDE,
            highlightcolor=AZUL,
            insertbackground=TEXTO
        )
        motivo.grid(row=10, column=0, columnspan=2, sticky="ew", pady=(0, 20))

        tk.Frame(panel_inc, bg=BORDE, height=1).grid(
            row=11, column=0, columnspan=2, sticky="ew", pady=(0, 18)
        )

        def limpiar():
            alumno_combo.set("")
            fecha_entry.set(date.today())
            tipo_combo.set("Selecciona un tipo")
            prioridad_var.set("Media")
            motivo.delete("1.0", "end")

        def registrar():
            alumno = alumno_combo.get()
            tipo = tipo_combo.get()
            fecha = fecha_entry.get().strip()
            descripcion = motivo.get("1.0", "end").strip()

            if alumno not in ALUMNOS:
                messagebox.showwarning(
                    "Dato faltante", "Busca y selecciona un alumno de la lista."
                )
                return

            if tipo not in ["Conducta", "Académico", "Incidente", "Otro"]:
                messagebox.showwarning(
                    "Dato faltante",
                    "Selecciona el tipo de incidencia."
                )
                return

            if not fecha:
                messagebox.showwarning(
                    "Dato faltante",
                    "Selecciona la fecha de la incidencia."
                )
                return

            if not descripcion:
                messagebox.showwarning(
                    "Dato faltante",
                    "Escribe la descripción de la incidencia."
                )
                return

            reg = guardar_incidencia(
                alumno, fecha, tipo, prioridad_var.get(), descripcion,
                NOMBRE_MAESTRO
            )

            messagebox.showinfo(
                "Registro exitoso",
                f"La incidencia de {alumno} se registró correctamente."
            )
            if messagebox.askyesno(
                "Imprimir incidencia",
                "¿Deseas imprimir el reporte de la incidencia ahora?"
            ):
                imprimir_incidencia(reg)
            limpiar()

        acciones = tk.Frame(panel_inc, bg=BLANCO)
        acciones.grid(row=12, column=0, columnspan=2, sticky="e")

        tk.Button(
            acciones, text="Limpiar", command=limpiar,
            bg=CAMPO, fg=TEXTO, activebackground=BORDE,
            activeforeground=TEXTO, font=("Segoe UI", 10, "bold"),
            relief="flat", bd=0, cursor="hand2", padx=18, pady=11,
            highlightthickness=1, highlightbackground=BORDE
        ).pack(side="left", padx=(0, 10))

        boton_padre(
            acciones, "Guardar incidencia", registrar
        ).pack(side="left")

        boton_padre(
            acciones, "Imprimir registradas",
            lambda: imprimir_registros("incidencias", GRUPO_MAESTRO)
        ).pack(side="left", padx=(10, 0))

    def pantalla_alertas():
        encabezado(
            "Alertas de inasistencias",
            f"Alumnos con {UMBRAL_ALERTA} o más faltas acumuladas. "
            "Un retardo cuenta como falta."
        )
        alertas = alumnos_en_alerta(ALUMNOS)

        panel_alertas = tarjeta(area_contenido, 20)
        panel_alertas.pack(fill="x")

        superior_al = tk.Frame(panel_alertas, bg=BLANCO)
        superior_al.pack(fill="x", pady=(0, 14))

        tk.Label(
            superior_al, text=f"Alumnos en alerta: {len(alertas)}",
            bg=BLANCO, fg=MARINO, font=("Segoe UI", 14, "bold")
        ).pack(side="left")

        if not alertas:
            tk.Label(
                panel_alertas,
                text="Ningún alumno ha llegado al límite de faltas.",
                bg=BLANCO, fg=SECUNDARIO, font=("Segoe UI", 10)
            ).pack(anchor="w", pady=10)
            return

        tabla_al = ttk.Treeview(
            panel_alertas, style="Tabla.Treeview",
            columns=("alumno", "faltas", "retardos", "total", "ultima"),
            show="headings", height=min(max(len(alertas), 3), 12),
            selectmode="browse"
        )
        for col, texto, ancho in (
            ("alumno", "Alumno", 260), ("faltas", "Faltas", 80),
            ("retardos", "Retardos", 90), ("total", "Total", 80),
            ("ultima", "Última fecha", 120)
        ):
            tabla_al.heading(col, text=texto)
            tabla_al.column(
                col, width=ancho, anchor="w" if col == "alumno" else "center"
            )
        tabla_al.pack(fill="x")
        for a in alertas:
            tabla_al.insert("", "end", values=(
                a["alumno"], a["faltas"], a["retardos"], a["total"],
                a["ultima"] or "—"
            ))

        def imprimir_seleccionada():
            seleccion = tabla_al.selection()
            if not seleccion:
                messagebox.showwarning(
                    "Sin selección", "Selecciona un alumno de la tabla."
                )
                return
            imprimir_alerta(alertas[tabla_al.index(seleccion[0])])

        boton_padre(
            superior_al, "Imprimir lista",
            lambda: imprimir_alertas(alertas, GRUPO_MAESTRO)
        ).pack(side="right")
        boton_padre(
            superior_al, "Imprimir seleccionada", imprimir_seleccionada
        ).pack(side="right", padx=(0, 10))

    def pantalla_perfil():
        encabezado(
            "Perfil del docente",
            "Información de la cuenta y datos asignados."
        )

        panel_perfil = tarjeta(area_contenido, 24)
        panel_perfil.pack(fill="x", pady=(0, 18))

        superior = tk.Frame(panel_perfil, bg=BLANCO)
        superior.pack(fill="x")

        avatar = tk.Frame(
            superior,
            bg=AZUL_SUAVE,
            width=86,
            height=86
        )
        avatar.pack(side="left", padx=(0, 18))
        avatar.pack_propagate(False)

        iniciales = "".join(
            parte[0] for parte in NOMBRE_MAESTRO.split()[:2]
        )

        tk.Label(
            avatar,
            text=iniciales,
            bg=AZUL_SUAVE,
            fg=AZUL,
            font=("Segoe UI", 24, "bold")
        ).pack(expand=True)

        datos = tk.Frame(superior, bg=BLANCO)
        datos.pack(side="left", fill="both", expand=True)

        tk.Label(
            datos,
            text=NOMBRE_MAESTRO,
            bg=BLANCO,
            fg=MARINO,
            font=("Segoe UI", 19, "bold")
        ).pack(anchor="w", pady=(5, 4))

        tk.Label(
            datos,
            text="Docente de educación primaria",
            bg=BLANCO,
            fg=SECUNDARIO,
            font=("Segoe UI", 10)
        ).pack(anchor="w", pady=(0, 10))

        tk.Label(
            datos,
            text="CUENTA ACTIVA",
            bg=VERDE_SUAVE,
            fg=VERDE,
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=5
        ).pack(anchor="w")

        separador(panel_perfil)

        columnas = tk.Frame(panel_perfil, bg=BLANCO)
        columnas.pack(fill="x")

        laboral = tk.Frame(
            columnas,
            bg=CAMPO,
            padx=18,
            pady=18,
            highlightbackground=BORDE,
            highlightthickness=1
        )
        laboral.pack(side="left", fill="both", expand=True, padx=(0, 8))

        emergencia = tk.Frame(
            columnas,
            bg=CAMPO,
            padx=18,
            pady=18,
            highlightbackground=BORDE,
            highlightthickness=1
        )
        emergencia.pack(side="left", fill="both", expand=True, padx=(8, 0))

        tk.Label(
            laboral,
            text="INFORMACIÓN LABORAL",
            bg=CAMPO,
            fg=AZUL,
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", pady=(0, 12))

        datos_laborales = [
            ("Cargo", "Docente"),
            ("Grupo asignado", GRUPO_MAESTRO),
            ("Plantel", PLANTEL),
            ("Hora de entrada", REGISTRO_DOCENTE.get("entrada") or "—"),
            ("Hora de salida", REGISTRO_DOCENTE.get("salida") or "—")
        ]

        for titulo, valor in datos_laborales:
            tk.Label(
                laboral,
                text=titulo,
                bg=CAMPO,
                fg=SECUNDARIO,
                font=("Segoe UI", 9)
            ).pack(anchor="w", pady=(6, 2))

            tk.Label(
                laboral,
                text=valor,
                bg=CAMPO,
                fg=TEXTO,
                font=("Segoe UI", 10, "bold"),
                wraplength=300,
                justify="left"
            ).pack(anchor="w")

        tk.Label(
            emergencia,
            text="CONTACTO DE EMERGENCIA",
            bg=CAMPO,
            fg=VERDE,
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", pady=(0, 12))

        datos_emergencia = [
            ("Nombre", REGISTRO_DOCENTE.get("contacto_nombre") or "—"),
            ("Relación", REGISTRO_DOCENTE.get("contacto") or "—"),
            ("Teléfono", REGISTRO_DOCENTE.get("emergencia") or "—")
        ]

        for titulo, valor in datos_emergencia:
            tk.Label(
                emergencia,
                text=titulo,
                bg=CAMPO,
                fg=SECUNDARIO,
                font=("Segoe UI", 9)
            ).pack(anchor="w", pady=(6, 2))

            tk.Label(
                emergencia,
                text=valor,
                bg=CAMPO,
                fg=TEXTO,
                font=("Segoe UI", 10, "bold")
            ).pack(anchor="w")

        tk.Label(
            emergencia,
            text="Para modificar estos datos, solicita una actualización a la dirección escolar.",
            bg=CAMPO,
            fg=SECUNDARIO,
            font=("Segoe UI", 9),
            wraplength=300,
            justify="left"
        ).pack(anchor="w", pady=(18, 0))

    def pantalla_diccionario():
        encabezado(
            "Diccionario Inglés–Español",
            "Consulta el diccionario en español y su versión en inglés."
        )
        VisorPDF(
            area_contenido, fondo=FONDO, tarjeta=BLANCO, borde=BORDE,
            acento=AZUL, acento_oscuro=AZUL_HOVER, acento_claro=AZUL_SUAVE,
            texto=TEXTO, suave=SECUNDARIO
        ).pack(fill="x")

    def cerrar_sesion_maestro():
        if messagebox.askyesno("Cerrar sesión", "¿Deseas volver al inicio de sesión?"):
            root.unbind_all("<MouseWheel>")
            root.unbind_all("<Button-4>")
            root.unbind_all("<Button-5>")
            root.destroy()
            ventana.deiconify()
            ventana.state("zoomed")
            entrada_usuario.delete(0, tk.END)
            entrada_contrasena.delete(0, tk.END)
            entrada_codigo.delete(0, tk.END)
            var_codigo.set(False)
            mostrar_codigo()
            entrada_usuario.focus_set()

    def crear_app():
        nonlocal area_contenido, botones_menu, lienzo_contenido

        for widget in root.winfo_children():
            widget.destroy()

        botones_menu = {}

        barra_lateral = tk.Frame(root, bg=MARINO, width=235)
        barra_lateral.pack(side="left", fill="y")
        barra_lateral.pack_propagate(False)

        def ajustar_ancho_docente(event=None):
            ancho_ventana = root.winfo_width()
            barra_lateral.config(width=145 if ancho_ventana < 700 else (170 if ancho_ventana < 900 else 235))

        root.bind("<Configure>", ajustar_ancho_docente, add="+")

        tk.Label(
            barra_lateral,
            text="GESTIÓN ESCOLAR",
            bg=MARINO,
            fg="#9EBBFF",
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", padx=22, pady=(28, 4))

        tk.Label(
            barra_lateral,
            text="Panel docente",
            bg=MARINO,
            fg=BLANCO,
            font=("Segoe UI", 18, "bold")
        ).pack(anchor="w", padx=22, pady=(0, 24))

        tk.Frame(
            barra_lateral,
            bg="#304666",
            height=1
        ).pack(fill="x", padx=18, pady=(0, 18))

        tk.Label(
            barra_lateral,
            text="MENÚ PRINCIPAL",
            bg=MARINO,
            fg="#91A4BF",
            font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", padx=22, pady=(0, 10))

        opciones = [
            ("Inicio", pantalla_inicio),
            ("Asistencias", pantalla_asistencias),
            ("Justificantes", pantalla_justificantes),
            ("Incidencias", pantalla_incidencias),
            ("Alertas", pantalla_alertas),
            ("Diccionario Inglés–Español", pantalla_diccionario),
            ("Mi perfil", pantalla_perfil)
        ]

        for nombre, funcion in opciones:
            boton = tk.Button(
                barra_lateral,
                text="   " + nombre,
                command=lambda n=nombre, f=funcion: abrir_pantalla(n, f),
                bg=MARINO,
                fg=BLANCO,
                activebackground=MARINO_CLARO,
                activeforeground=BLANCO,
                font=("Segoe UI", 11, "bold"),
                anchor="w",
                relief="flat",
                bd=0,
                padx=16,
                pady=14,
                cursor="hand2"
            )
            boton.pack(fill="x", padx=10, pady=3)
            botones_menu[nombre] = boton

        tk.Frame(
            barra_lateral,
            bg="#304666",
            height=1
        ).pack(fill="x", padx=18, pady=(22, 16))

        tk.Label(
            barra_lateral,
            text="SESIÓN ACTIVA",
            bg=MARINO,
            fg="#91A4BF",
            font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", padx=22)

        tk.Label(
            barra_lateral,
            text=NOMBRE_MAESTRO,
            bg=MARINO,
            fg=BLANCO,
            font=("Segoe UI", 10, "bold"),
            wraplength=185,
            justify="left"
        ).pack(anchor="w", padx=22, pady=(7, 3))

        tk.Label(
            barra_lateral,
            text=f"Grupo {GRUPO_MAESTRO}",
            bg=MARINO,
            fg="#AABBD0",
            font=("Segoe UI", 9)
        ).pack(anchor="w", padx=22)

        tk.Button(
            barra_lateral,
            text="Cerrar sesión",
            command=cerrar_sesion_maestro,
            bg="#D94F54",
            fg=BLANCO,
            activebackground="#B9383E",
            activeforeground=BLANCO,
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            pady=11
        ).pack(side="bottom", fill="x", padx=12, pady=18)

        principal = tk.Frame(root, bg=FONDO)
        principal.pack(side="left", fill="both", expand=True)

        barra_superior = tk.Frame(
            principal,
            bg=BLANCO,
            height=66,
            highlightbackground=BORDE,
            highlightthickness=1
        )
        barra_superior.pack(fill="x")
        barra_superior.pack_propagate(False)

        tk.Label(
            barra_superior,
            text=PLANTEL,
            bg=BLANCO,
            fg=MARINO,
            font=("Segoe UI", 11, "bold")
        ).pack(side="left", padx=28)

        tk.Label(
            barra_superior,
            text=date.today().strftime("%d/%m/%Y"),
            bg=BLANCO,
            fg=SECUNDARIO,
            font=("Segoe UI", 10)
        ).pack(side="right", padx=28)

        zona_desplazable = tk.Frame(principal, bg=FONDO)
        zona_desplazable.pack(fill="both", expand=True)

        lienzo_contenido = tk.Canvas(
            zona_desplazable,
            bg=FONDO,
            highlightthickness=0,
            borderwidth=0
        )
        barra_contenido = ttk.Scrollbar(
            zona_desplazable,
            orient="vertical",
            command=lienzo_contenido.yview
        )
        lienzo_contenido.configure(yscrollcommand=barra_contenido.set)
        barra_contenido.pack(side="right", fill="y")
        lienzo_contenido.pack(side="left", fill="both", expand=True)

        area_contenido = tk.Frame(
            lienzo_contenido,
            bg=FONDO,
            padx=12,
            pady=16
        )
        ventana_contenido = lienzo_contenido.create_window(
            (0, 0), window=area_contenido, anchor="nw"
        )

        estado_barra_docente = {"visible": True, "pendiente": False}

        def revisar_barra_docente():
            estado_barra_docente["pendiente"] = False
            try:
                if not lienzo_contenido.winfo_exists():
                    return
                necesita = (
                    area_contenido.winfo_reqheight()
                    > lienzo_contenido.winfo_height() > 1
                )
            except tk.TclError:
                return
            if necesita and not estado_barra_docente["visible"]:
                barra_contenido.pack(
                    side="right", fill="y", before=lienzo_contenido
                )
                estado_barra_docente["visible"] = True
            elif not necesita and estado_barra_docente["visible"]:
                barra_contenido.pack_forget()
                estado_barra_docente["visible"] = False

        def actualizar_region_docente(event=None):
            lienzo_contenido.configure(
                scrollregion=lienzo_contenido.bbox("all")
            )
            if not estado_barra_docente["pendiente"]:
                estado_barra_docente["pendiente"] = True
                lienzo_contenido.after_idle(revisar_barra_docente)

        def ajustar_lienzo_docente(event):
            lienzo_contenido.itemconfigure(
                ventana_contenido, width=event.width
            )
            actualizar_region_docente()

        area_contenido.bind("<Configure>", actualizar_region_docente)
        lienzo_contenido.bind("<Configure>", ajustar_lienzo_docente)

        def adaptar_espaciado_docente(event=None):
            ancho = root.winfo_width()
            if ancho < 760:
                area_contenido.configure(padx=10, pady=12)
            elif ancho < 1000:
                area_contenido.configure(padx=18, pady=18)
            else:
                area_contenido.configure(padx=28, pady=25)

        root.bind("<Configure>", adaptar_espaciado_docente, add="+")

        def desplazar_docente(event):
            desplazar_contenido_con_rueda(event, lienzo_contenido)
            return "break"

        def desplazar_docente_linux_arriba(event):
            desplazar_contenido_con_rueda(event, lienzo_contenido)
            return "break"

        def desplazar_docente_linux_abajo(event):
            desplazar_contenido_con_rueda(event, lienzo_contenido)
            return "break"

        root.bind_all("<MouseWheel>", desplazar_docente)
        root.bind_all("<Button-4>", desplazar_docente_linux_arriba)
        root.bind_all("<Button-5>", desplazar_docente_linux_abajo)

        actualizar_menu("Inicio")
        ALUMNOS[:] = lista_alumnos()
        pantalla_inicio()

    crear_app()
    root.protocol("WM_DELETE_WINDOW", cerrar_sesion_maestro)


def abrir_panel(usuario, rol):
    panel = tk.Toplevel(ventana)
    if rol == "Director":
        abrir_panel_director(panel)
    else:
        abrir_panel_maestro(panel, usuario)


def mostrar_codigo():
    if var_codigo.get():
        entrada_usuario.delete(0, tk.END)
        entrada_usuario.insert(0, "Director")
        entrada_codigo.pack_forget()
        entrada_codigo.delete(0, tk.END)
    else:
        entrada_codigo.pack_forget()
        entrada_codigo.delete(0, tk.END)


ventana = tk.Tk()
ventana.title("Sistema de control escolar")
ventana.geometry("1100x700")
ventana.minsize(320, 430)
ventana.resizable(True, True)
ventana.configure(bg=AZUL_OSCURO)
ventana.state("zoomed")

var_codigo = tk.BooleanVar(value=False)

contenedor = tk.Frame(ventana, bg=AZUL_OSCURO)
contenedor.pack(fill="both", expand=True, padx=20, pady=20)

izquierda = tk.Frame(
    contenedor,
    bg=AZUL_OSCURO,
    width=400
)
izquierda.pack(side="left", fill="both")
izquierda.pack_propagate(False)

espacio_imagen = tk.Frame(
    izquierda,
    bg=AZUL_OSCURO
)
espacio_imagen.pack(
    fill="both",
    expand=True,
    padx=28,
    pady=(28, 20)
)

ruta_logo_cecytem = Path(__file__).resolve().with_name("cecytem.png")
imagen_plantel_original = Image.open(ruta_logo_cecytem).convert("RGBA")
etiqueta_imagen_plantel = tk.Label(
    espacio_imagen,
    bg=AZUL_OSCURO,
    bd=0
)
etiqueta_imagen_plantel.pack(fill="both", expand=True)
referencia_imagen_plantel = None

def ajustar_imagen_plantel(event=None):
    global referencia_imagen_plantel
    ancho = max(10, espacio_imagen.winfo_width())
    alto = max(10, espacio_imagen.winfo_height())
    imagen = imagen_plantel_original.copy()
    imagen.thumbnail((ancho, alto), Image.Resampling.LANCZOS)
    referencia_imagen_plantel = ImageTk.PhotoImage(imagen)
    etiqueta_imagen_plantel.config(image=referencia_imagen_plantel)


espacio_imagen.bind("<Configure>", ajustar_imagen_plantel)

tk.Label(
    izquierda,
    text="SISTEMA DE\nALERTA TEMPRANA\nPRIMARIA NEZAHUALCOYOTL",
    font=("Arial", 15, "bold"),
    bg=AZUL_OSCURO,
    fg=BLANCO,
    justify="left"
).pack(anchor="w", padx=28, pady=(0, 12))

tk.Frame(
    izquierda,
    bg=AZUL,
    height=4,
    width=70
).pack(anchor="w", padx=28, pady=(0, 15))

tk.Label(
    izquierda,
    text="Plataforma para la gestión y el\n"
         "seguimiento de las actividades escolares.",
    font=("Arial", 11),
    bg=AZUL_OSCURO,
    fg=SUAVE,
    justify="left"
).pack(anchor="w", padx=28, pady=(0, 15))

tk.Label(
    izquierda,
    text="USO EXCLUSIVO DEL PERSONAL ESCOLAR",
    font=("Arial", 8, "bold"),
    bg=AZUL_OSCURO,
    fg=SUAVE
).pack(anchor="w", padx=28, pady=(0, 22))

derecha = tk.Frame(contenedor, bg=TARJETA)
derecha.pack(side="left", fill="both", expand=True)

formulario = tk.Frame(derecha, bg=TARJETA)
formulario.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.62)

ELEMENTOS_LOGIN = []


def registrar_login(widget, tamano, negrita=False, pady_int=None,
                    ipady=None, sep=None, fuente="Arial"):
    ELEMENTOS_LOGIN.append({
        "w": widget, "tam": tamano, "neg": negrita,
        "pady_int": pady_int, "ipady": ipady, "sep": sep, "fuente": fuente
    })


def calcular_escala():
    ancho = max(ventana.winfo_width(), 1)
    alto = max(ventana.winfo_height(), 1)
    return max(0.6, min(1.25, min(ancho / 1100, alto / 700)))


def ajustar_login(event=None):
    if event is not None and event.widget is not ventana:
        return

    ancho = ventana.winfo_width()
    esc = calcular_escala()

    if ancho < 760:
        if izquierda.winfo_manager():
            izquierda.pack_forget()
    else:
        if not izquierda.winfo_manager():
            izquierda.pack(side="left", fill="both", before=derecha)
        izquierda.config(width=300 if ancho < 1000 else 400)

    if ancho < 500:
        relancho = 0.92
    elif ancho < 760:
        relancho = 0.85
    elif ancho < 1000:
        relancho = 0.75
    else:
        relancho = 0.62
    formulario.place_configure(relwidth=relancho)

    for e in ELEMENTOS_LOGIN:
        w = e["w"]
        opciones = {}
        opciones["font"] = (
            e["fuente"], max(7, round(e["tam"] * esc)),
            "bold" if e["neg"] else "normal"
        )
        if e["pady_int"] is not None:
            opciones["pady"] = max(3, round(e["pady_int"] * esc))
        w.config(**opciones)

        pack_opts = {}
        if e["ipady"] is not None:
            pack_opts["ipady"] = max(3, round(e["ipady"] * esc))
        if e["sep"] is not None:
            arriba, abajo = e["sep"]
            pack_opts["pady"] = (round(arriba * esc), round(abajo * esc))
        if pack_opts:
            w.pack_configure(**pack_opts)


lbl_bienvenido = tk.Label(
    formulario, text="Bienvenido", font=("Arial", 27, "bold"),
    bg=TARJETA, fg=BLANCO
)
lbl_bienvenido.pack(anchor="w", pady=(0, 5))
registrar_login(lbl_bienvenido, 27, True, sep=(0, 5))

lbl_subtitulo = tk.Label(
    formulario, text="Inicia sesión para continuar",
    font=("Arial", 11), bg=TARJETA, fg=SUAVE
)
lbl_subtitulo.pack(anchor="w", pady=(0, 28))
registrar_login(lbl_subtitulo, 11, sep=(0, 28))


def crear_etiqueta(texto):
    etiqueta = tk.Label(
        formulario, text=texto, font=("Arial", 9, "bold"),
        bg=TARJETA, fg="#cbd5e1"
    )
    etiqueta.pack(anchor="w", pady=(0, 7))
    registrar_login(etiqueta, 9, True, sep=(0, 7))
    return etiqueta


def crear_entrada(mostrar=None):
    campo = tk.Entry(
        formulario, font=("Arial", 11), bg=CAMPO, fg=BLANCO,
        insertbackground=BLANCO, relief="flat", highlightthickness=1,
        highlightbackground=BORDE, highlightcolor=AZUL,
        show=mostrar or ""
    )
    campo.pack(fill="x", ipady=10, pady=(0, 18))
    registrar_login(campo, 11, ipady=10, sep=(0, 18))
    return campo


crear_etiqueta("USUARIO")
entrada_usuario = crear_entrada()

crear_etiqueta("CONTRASEÑA")
entrada_contrasena = crear_entrada("*")


def mostrar_contrasena():
    entrada_contrasena.config(show="")
    boton_ojo.config(text="🙈")


def ocultar_contrasena():
    entrada_contrasena.config(show="*")
    boton_ojo.config(text="👁️")


def alterar_contrasena():
    if entrada_contrasena.cget("show") == "*":
        mostrar_contrasena()
    else:
        ocultar_contrasena()


boton_ojo = tk.Button(
    entrada_contrasena,
    text="👁️",
    command=alterar_contrasena,
    bg=CAMPO,
    fg=BLANCO,
    relief="flat",
    cursor="hand2",
    font=("Segoe UI", 10)
)
boton_ojo.place(
    relx=1.0,
    rely=0.5,
    anchor="e",
    x=-8
)

entrada_codigo = tk.Entry(
    formulario, font=("Arial", 11), bg=CAMPO, fg=BLANCO,
    insertbackground=BLANCO, relief="flat", highlightthickness=1,
    highlightbackground=BORDE, show="*"
)

boton_entrar = tk.Button(
    formulario, text="Iniciar sesión", command=entrar,
    font=("Arial", 11, "bold"), bg=AZUL, fg=AZUL_OSCURO,
    activebackground="#33d0ff", activeforeground=AZUL_OSCURO,
    relief="flat", cursor="hand2", pady=12
)
boton_entrar.pack(fill="x", pady=(10, 18))
registrar_login(boton_entrar, 11, True, pady_int=12, sep=(10, 18))

# Solo aparece durante la primera configuración, si aún no existe Director.
if not _buscar_cuenta(USUARIO_DIRECTOR)[0]:
    separador_login = tk.Frame(formulario, bg=BORDE, height=1)
    separador_login.pack(fill="x", pady=(0, 17))

    boton_crear = tk.Button(
        formulario, text="Configurar cuenta de dirección",
        command=registrar_usuario,
        font=("Arial", 10, "bold"), bg=BOTON_SECUNDARIO, fg=SUAVE,
        activebackground="#2a3b70", activeforeground=BLANCO,
        relief="flat", cursor="hand2", pady=11
    )
    boton_crear.pack(fill="x")
    registrar_login(boton_crear, 10, True, pady_int=11)

ventana.bind("<Configure>", ajustar_login, add="+")
ventana.after(100, ajustar_login)

ventana.mainloop()