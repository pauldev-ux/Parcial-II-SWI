import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { PoliticaService } from '../../../services/politica.service';
import { FormularioService } from '../../../services/formulario.service';
import { DepartamentoService } from '../../../services/departamento.service';
import { UsuarioService } from '../../../services/usuario.service';
import { Conexion, Formulario, Nodo, PoliticaNegocio, TipoNodo } from '../../../models';

@Component({
  selector: 'app-politica-editor',
  templateUrl: './politica-editor.component.html',
  styleUrls: ['./politica-editor.component.css']
})
export class PoliticaEditorComponent implements OnInit {
  @ViewChild('canvas') canvasRef!: ElementRef<SVGSVGElement>;

  politicaId: string | null = null;

  nombre = '';
  descripcion = '';
  nodos: Nodo[] = [];
  conexiones: Conexion[] = [];

  departamentos: { nombre: string }[] = [];
  formularios: Formulario[] = [];

  seleccionNodo: Nodo | null = null;
  seleccionConexion: Conexion | null = null;

  // Modo conexión: al activarlo, el siguiente clic en dos nodos crea una transición
  modoConexion = false;
  nodoOrigenTemporal: string | null = null;

  cargando = false;
  guardando = false;
  error: string | null = null;
  exito: string | null = null;

  private contadorNodo = 0;
  private contadorConexion = 0;

  // Estado de arrastre
  private nodoArrastrado: Nodo | null = null;
  private offsetX = 0;
  private offsetY = 0;

  tiposFlujo = ['lineal', 'alternativo', 'iterativo', 'paralelo'];

  // ===== Geometría de calles (swimlanes) =====
  /** Ancho reservado a la izquierda para las etiquetas de cada calle */
  readonly MARGEN_IZQ = 160;
  /** Alto de cada calle/departamento */
  readonly ALTO_CARRIL = 150;
  /** Ancho total del lienzo (en unidades del viewBox) */
  readonly ANCHO_LIENZO = 1100;

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private politicaService: PoliticaService,
    private formularioService: FormularioService,
    private departamentoService: DepartamentoService,
    private usuarioService: UsuarioService
  ) {}

  ngOnInit(): void {
    this.cargarDepartamentos();
    this.cargarFormularios();

    this.politicaId = this.route.snapshot.paramMap.get('id');
    if (this.politicaId) {
      this.cargarPolitica(this.politicaId);
    }
  }

  cargarDepartamentos(): void {
    this.departamentoService.listar(true).subscribe({
      next: (data) => (this.departamentos = (data || []).map((d) => ({ nombre: d.nombre }))),
      error: () => (this.departamentos = [])
    });
  }

  cargarFormularios(): void {
    this.formularioService.listarFormularios().subscribe({
      next: (data) => (this.formularios = data || []),
      error: () => (this.formularios = [])
    });
  }

  cargarPolitica(id: string): void {
    this.cargando = true;
    this.politicaService.obtenerPolitica(id).subscribe({
      next: (p) => {
        this.nombre = p.nombre;
        this.descripcion = p.descripcion;
        this.nodos = (p.nodos || []).map((n: any, i: number) => this.normalizarNodo(n, i));
        this.conexiones = (p.conexiones || []) as Conexion[];
        this.contadorNodo = this.nodos.length;
        this.contadorConexion = this.conexiones.length;
        this.cargando = false;
      },
      error: () => {
        this.error = 'No se pudo cargar la política';
        this.cargando = false;
      }
    });
  }

  /** Garantiza que un nodo cargado tenga todos los campos visuales */
  private normalizarNodo(n: any, i: number): Nodo {
    return {
      id: n.id || 'nodo_' + i,
      nombre: n.nombre || 'Actividad',
      departamento: n.departamento || '',
      descripcion: n.descripcion || '',
      tipo_nodo: n.tipo_nodo || 'actividad',
      tipo_flujo: n.tipo_flujo || 'lineal',
      requiere_formulario: n.requiere_formulario !== undefined ? n.requiere_formulario : true,
      formulario_id: n.formulario_id || null,
      permiso_documental: n.permiso_documental || 'ACCESO_COMPLETO',
      x: n.x !== undefined ? n.x : 120 + (i % 4) * 180,
      y: n.y !== undefined ? n.y : 100 + Math.floor(i / 4) * 140,
      orden: n.orden !== undefined ? n.orden : i
    };
  }

  // ===================== Crear nodos =====================
  agregarNodo(tipo: TipoNodo): void {
    this.contadorNodo++;
    const base = {
      id: 'nodo_' + Date.now() + '_' + this.contadorNodo,
      tipo_nodo: tipo,
      tipo_flujo: 'lineal' as Nodo['tipo_flujo'],
      requiere_formulario: tipo === 'actividad',
      formulario_id: null,
      permiso_documental: 'ACCESO_COMPLETO' as Nodo['permiso_documental'],
      departamento: '',
      descripcion: '',
      x: this.MARGEN_IZQ + 90 + (this.contadorNodo % 5) * 60,
      y: this.centroCarrilY(this.carriles.length - 1) + (this.contadorNodo % 3) * 20,
      orden: this.nodos.length
    };

    const nombres: Record<TipoNodo, string> = {
      inicio: 'Inicio',
      fin: 'Fin',
      actividad: 'Nueva actividad',
      decision: '¿Condición?',
      fork: 'Bifurcar (paralelo)',
      join: 'Unir (sincronizar)',
      merge: 'Combinar'
    };

    const nodo: Nodo = { ...base, nombre: nombres[tipo] };
    this.nodos.push(nodo);
    this.seleccionar(nodo);
  }

  // ===================== Selección =====================
  seleccionar(nodo: Nodo): void {
    if (this.modoConexion) {
      this.gestionarConexion(nodo);
      return;
    }
    this.seleccionNodo = nodo;
    this.seleccionConexion = null;
  }

  seleccionarConexion(con: Conexion): void {
    this.seleccionConexion = con;
    this.seleccionNodo = null;
  }

  // ===================== Conexiones =====================
  alternarModoConexion(): void {
    this.modoConexion = !this.modoConexion;
    this.nodoOrigenTemporal = null;
    if (this.modoConexion) {
      this.seleccionNodo = null;
      this.seleccionConexion = null;
    }
  }

  private gestionarConexion(nodo: Nodo): void {
    if (!this.nodoOrigenTemporal) {
      this.nodoOrigenTemporal = nodo.id;
      return;
    }
    if (this.nodoOrigenTemporal === nodo.id) {
      // mismo nodo: cancelar
      this.nodoOrigenTemporal = null;
      return;
    }
    this.contadorConexion++;
    const origen = this.nodos.find((n) => n.id === this.nodoOrigenTemporal);
    const con: Conexion = {
      id: 'con_' + Date.now() + '_' + this.contadorConexion,
      nodo_origen: this.nodoOrigenTemporal,
      nodo_destino: nodo.id,
      tipo: origen?.tipo_nodo === 'decision' ? 'condicional' : 'lineal',
      condicion: ''
    };
    this.conexiones.push(con);
    this.nodoOrigenTemporal = null;
    this.modoConexion = false;
    this.seleccionarConexion(con);
  }

  eliminarConexion(con: Conexion): void {
    this.conexiones = this.conexiones.filter((c) => c.id !== con.id);
    if (this.seleccionConexion?.id === con.id) {
      this.seleccionConexion = null;
    }
  }

  eliminarNodo(nodo: Nodo): void {
    this.nodos = this.nodos.filter((n) => n.id !== nodo.id);
    this.conexiones = this.conexiones.filter(
      (c) => c.nodo_origen !== nodo.id && c.nodo_destino !== nodo.id
    );
    if (this.seleccionNodo?.id === nodo.id) {
      this.seleccionNodo = null;
    }
  }

  // ===================== Arrastre de nodos =====================
  iniciarArrastre(evento: MouseEvent, nodo: Nodo): void {
    if (this.modoConexion) {
      return;
    }
    evento.stopPropagation();
    this.nodoArrastrado = nodo;
    const punto = this.puntoEnLienzo(evento);
    this.offsetX = punto.x - nodo.x;
    this.offsetY = punto.y - nodo.y;
    this.seleccionNodo = nodo;
    this.seleccionConexion = null;
  }

  moverArrastre(evento: MouseEvent): void {
    if (!this.nodoArrastrado) {
      return;
    }
    const punto = this.puntoEnLienzo(evento);
    this.nodoArrastrado.x = Math.max(this.MARGEN_IZQ + 40, Math.round(punto.x - this.offsetX));
    this.nodoArrastrado.y = Math.max(30, Math.min(this.altoLienzo - 30, Math.round(punto.y - this.offsetY)));
  }

  finalizarArrastre(): void {
    // Al soltar, el nodo adopta el departamento de la calle donde quedó.
    if (this.nodoArrastrado &&
        (this.nodoArrastrado.tipo_nodo === 'actividad' || this.nodoArrastrado.tipo_nodo === 'decision')) {
      const carril = this.carrilDeY(this.nodoArrastrado.y);
      this.nodoArrastrado.departamento = carril.nombre === 'Sin asignar' ? '' : carril.nombre;
    }
    this.nodoArrastrado = null;
  }

  /** Convierte coordenadas de pantalla a coordenadas del viewBox del SVG. */
  private puntoEnLienzo(evento: MouseEvent): { x: number; y: number } {
    const svg = this.canvasRef?.nativeElement;
    if (svg && typeof svg.getScreenCTM === 'function') {
      const ctm = svg.getScreenCTM();
      if (ctm) {
        const pt = svg.createSVGPoint();
        pt.x = evento.clientX;
        pt.y = evento.clientY;
        const loc = pt.matrixTransform(ctm.inverse());
        return { x: loc.x, y: loc.y };
      }
    }
    return { x: evento.offsetX, y: evento.offsetY };
  }

  clicLienzo(): void {
    // clic en zona vacía: limpia selección (si no se está conectando)
    if (!this.modoConexion) {
      this.seleccionNodo = null;
      this.seleccionConexion = null;
    }
  }

  // ===================== Calles / swimlanes =====================
  /**
   * Lista ordenada de calles (una por departamento responsable) más una
   * calle final "Sin asignar". El orden es: departamentos cargados primero,
   * luego cualquier departamento presente en nodos que no esté en la lista.
   */
  get carriles(): { nombre: string; indice: number }[] {
    const nombres: string[] = [];
    this.departamentos.forEach((d) => {
      if (d.nombre && !nombres.includes(d.nombre)) {
        nombres.push(d.nombre);
      }
    });
    this.nodos.forEach((n) => {
      if (n.departamento && !nombres.includes(n.departamento)) {
        nombres.push(n.departamento);
      }
    });
    nombres.push('Sin asignar');
    return nombres.map((nombre, indice) => ({ nombre, indice }));
  }

  /** Alto total del lienzo según el número de calles */
  get altoLienzo(): number {
    return Math.max(640, this.carriles.length * this.ALTO_CARRIL);
  }

  /** Centro vertical (y) de la calle de índice dado */
  centroCarrilY(indice: number): number {
    return indice * this.ALTO_CARRIL + this.ALTO_CARRIL / 2;
  }

  /** Índice de la calle que corresponde a un nombre de departamento */
  indiceCarrilDeNombre(nombre: string): number {
    const objetivo = nombre || 'Sin asignar';
    const c = this.carriles.find((x) => x.nombre === objetivo);
    return c ? c.indice : this.carriles.length - 1;
  }

  /** Calle en la que cae una coordenada y */
  carrilDeY(y: number): { nombre: string; indice: number } {
    const carriles = this.carriles;
    const idx = Math.min(carriles.length - 1, Math.max(0, Math.floor(y / this.ALTO_CARRIL)));
    return carriles[idx];
  }

  /** Al cambiar el departamento desde el panel, el nodo salta a su calle */
  onDepartamentoCambiado(nodo: Nodo): void {
    nodo.y = this.centroCarrilY(this.indiceCarrilDeNombre(nodo.departamento));
  }

  /** Acomoda todos los nodos dentro de la calle de su departamento */
  organizarEnCarriles(): void {
    const porCarril: { [idx: number]: Nodo[] } = {};
    this.nodos.forEach((n) => {
      const idx = this.indiceCarrilDeNombre(n.departamento);
      if (!porCarril[idx]) {
        porCarril[idx] = [];
      }
      porCarril[idx].push(n);
    });
    Object.keys(porCarril).forEach((k) => {
      const idx = +k;
      const lista = porCarril[idx].sort((a, b) => (a.x - b.x) || (a.orden - b.orden));
      lista.forEach((n, pos) => {
        n.x = this.MARGEN_IZQ + 90 + pos * 180;
        n.y = this.centroCarrilY(idx);
      });
    });
  }

  trackByCarril(_: number, c: { nombre: string }): string {
    return c.nombre;
  }

  // ===================== Geometría para el SVG =====================
  nodoPorId(id: string): Nodo | undefined {
    return this.nodos.find((n) => n.id === id);
  }

  centroX(nodo?: Nodo): number {
    return nodo ? nodo.x : 0;
  }

  centroY(nodo?: Nodo): number {
    return nodo ? nodo.y : 0;
  }

  etiquetaConexionX(con: Conexion): number {
    const o = this.nodoPorId(con.nodo_origen);
    const d = this.nodoPorId(con.nodo_destino);
    return o && d ? (o.x + d.x) / 2 : 0;
  }

  etiquetaConexionY(con: Conexion): number {
    const o = this.nodoPorId(con.nodo_origen);
    const d = this.nodoPorId(con.nodo_destino);
    return o && d ? (o.y + d.y) / 2 - 6 : 0;
  }

  nombreFormulario(id?: string | null): string {
    if (!id) { return ''; }
    const f = this.formularios.find((x) => x.id === id);
    return f ? f.nombre : '';
  }

  // ===================== Guardado =====================
  guardar(): void {
    this.error = null;
    this.exito = null;

    if (!this.nombre.trim()) {
      this.error = 'La política debe tener un nombre';
      return;
    }
    if (this.nodos.length === 0) {
      this.error = 'Agrega al menos un nodo al diagrama';
      return;
    }

    // Departamentos derivados de las actividades
    const departamentos = Array.from(
      new Set(
        this.nodos
          .filter((n) => n.tipo_nodo === 'actividad' && n.departamento)
          .map((n) => n.departamento)
      )
    );

    const datos: PoliticaNegocio = {
      nombre: this.nombre.trim(),
      descripcion: this.descripcion.trim(),
      nodos: this.nodos,
      conexiones: this.conexiones,
      departamentos,
      estado: 'borrador',
      creado_por: '',
      colaboradores: []
    };

    this.guardando = true;
    const usuario = this.usuarioService.obtenerUsuarioActualValue();
    const creadoPor = usuario?.nombre || usuario?.username || 'desconocido';

    if (this.politicaId) {
      this.politicaService.actualizarPolitica(this.politicaId, {
        nombre: datos.nombre,
        descripcion: datos.descripcion,
        nodos: datos.nodos,
        conexiones: datos.conexiones,
        departamentos
      }).subscribe({
        next: () => {
          this.exito = 'Política actualizada correctamente';
          this.guardando = false;
        },
        error: () => {
          this.error = 'Error al actualizar la política';
          this.guardando = false;
        }
      });
    } else {
      this.politicaService.crearPolitica(datos, creadoPor).subscribe({
        next: (creada) => {
          this.exito = 'Política creada correctamente';
          this.guardando = false;
          if (creada.id) {
            this.politicaId = creada.id;
            this.router.navigate(['/politicas', creada.id, 'editar']);
          }
        },
        error: () => {
          this.error = 'Error al crear la política';
          this.guardando = false;
        }
      });
    }
  }

  volver(): void {
    this.router.navigate(['/politicas']);
  }

  trackByNodo(_: number, n: Nodo): string {
    return n.id;
  }

  trackByConexion(_: number, c: Conexion): string {
    return c.id;
  }
}
