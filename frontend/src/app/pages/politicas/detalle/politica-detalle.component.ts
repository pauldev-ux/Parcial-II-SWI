import { Component, OnInit } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { forkJoin } from 'rxjs';
import { PoliticaService } from '../../../services/politica.service';
import { FormularioService } from '../../../services/formulario.service';
import { RespuestaService } from '../../../services/respuesta.service';
import { UsuarioService } from '../../../services/usuario.service';
import { EnvioFormulario } from '../../../components/form-renderer/form-renderer.component';
import { Conexion, Formulario, Nodo, PoliticaNegocio, RespuestaFormulario } from '../../../models';

@Component({
  selector: 'app-politica-detalle',
  templateUrl: './politica-detalle.component.html',
  styleUrls: ['./politica-detalle.component.css']
})
export class PoliticaDetalleComponent implements OnInit {
  politicaId!: string;
  politica: PoliticaNegocio | null = null;

  nodos: Nodo[] = [];
  conexiones: Conexion[] = [];

  cargando = false;
  error: string | null = null;

  // Ejecución de formulario
  nodoEnEjecucion: Nodo | null = null;
  formularioActivo: Formulario | null = null;
  cargandoFormulario = false;
  datosCapturados: { [key: string]: any } | null = null;
  guardandoRespuesta = false;
  respuestaGuardada: RespuestaFormulario | null = null;
  errorGuardado: string | null = null;

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private politicaService: PoliticaService,
    private formularioService: FormularioService,
    public respuestaService: RespuestaService,
    private usuarioService: UsuarioService
  ) {}

  ngOnInit(): void {
    this.politicaId = this.route.snapshot.paramMap.get('id') || '';
    this.cargar();
  }

  cargar(): void {
    this.cargando = true;
    this.politicaService.obtenerPolitica(this.politicaId).subscribe({
      next: (p) => {
        this.politica = p;
        this.nodos = (p.nodos || []).map((n: any, i: number) => this.normalizarNodo(n, i));
        this.conexiones = (p.conexiones || []) as Conexion[];
        this.cargando = false;
      },
      error: () => {
        this.error = 'No se pudo cargar la política';
        this.cargando = false;
      }
    });
  }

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
      x: n.x !== undefined ? n.x : 120 + (i % 4) * 180,
      y: n.y !== undefined ? n.y : 100 + Math.floor(i / 4) * 140,
      orden: n.orden !== undefined ? n.orden : i
    };
  }

  get actividades(): Nodo[] {
    return this.nodos
      .filter((n) => n.tipo_nodo === 'actividad')
      .sort((a, b) => (a.orden || 0) - (b.orden || 0));
  }

  // ===== Calles / swimlanes (solo lectura) =====
  readonly MARGEN_IZQ = 160;
  readonly ANCHO_LIENZO = 1100;

  /** Indica si hay departamentos asignados para dibujar calles */
  get mostrarCarriles(): boolean {
    return this.nodos.some((n) => !!n.departamento);
  }

  /** Alto del lienzo ajustado al nodo más bajo */
  get altoLienzo(): number {
    const maxY = this.nodos.reduce((m, n) => Math.max(m, n.y), 0);
    return Math.max(640, maxY + 90);
  }

  /** Calles derivadas de los departamentos de los nodos (banda que los envuelve) */
  get carriles(): { nombre: string; y: number; alto: number; centroY: number }[] {
    const grupos: { [dep: string]: number[] } = {};
    this.nodos.forEach((n) => {
      const dep = n.departamento || 'Sin asignar';
      if (!grupos[dep]) {
        grupos[dep] = [];
      }
      grupos[dep].push(n.y);
    });
    return Object.keys(grupos).map((dep) => {
      const ys = grupos[dep];
      const y = Math.max(0, Math.min(...ys) - 55);
      const maxY = Math.max(...ys) + 55;
      return { nombre: dep, y, alto: maxY - y, centroY: (y + maxY) / 2 };
    });
  }

  trackByCarril(_: number, c: { nombre: string }): string {
    return c.nombre;
  }

  // ===== Geometría (solo lectura) =====
  nodoPorId(id: string): Nodo | undefined {
    return this.nodos.find((n) => n.id === id);
  }
  cx(n?: Nodo): number { return n ? n.x : 0; }
  cy(n?: Nodo): number { return n ? n.y : 0; }
  etqX(c: Conexion): number {
    const o = this.nodoPorId(c.nodo_origen); const d = this.nodoPorId(c.nodo_destino);
    return o && d ? (o.x + d.x) / 2 : 0;
  }
  etqY(c: Conexion): number {
    const o = this.nodoPorId(c.nodo_origen); const d = this.nodoPorId(c.nodo_destino);
    return o && d ? (o.y + d.y) / 2 - 6 : 0;
  }

  // ===== Ejecución del formulario asociado =====
  ejecutar(nodo: Nodo): void {
    this.datosCapturados = null;
    this.respuestaGuardada = null;
    this.errorGuardado = null;
    this.formularioActivo = null;
    this.nodoEnEjecucion = nodo;

    if (!nodo.formulario_id) {
      this.error = 'Esta actividad no tiene un formulario asociado';
      return;
    }
    this.error = null;
    this.cargandoFormulario = true;
    this.formularioService.obtenerFormulario(nodo.formulario_id).subscribe({
      next: (f) => {
        this.formularioActivo = f;
        this.cargandoFormulario = false;
      },
      error: () => {
        this.error = 'No se pudo cargar el formulario asociado';
        this.cargandoFormulario = false;
      }
    });
  }

  onEnviarFormulario(envio: EnvioFormulario): void {
    this.datosCapturados = envio.datos;
    this.respuestaGuardada = null;
    this.errorGuardado = null;

    if (!this.nodoEnEjecucion) {
      return;
    }

    const usuario = this.usuarioService.obtenerUsuarioActualValue();
    const registradoPor = usuario?.nombre || usuario?.username || null;

    this.guardandoRespuesta = true;
    this.respuestaService.crear({
      politica_id: this.politicaId,
      nodo_id: this.nodoEnEjecucion.id,
      formulario_id: this.formularioActivo?.id || null,
      formulario_nombre: this.formularioActivo?.nombre || null,
      datos: envio.datos,
      registrado_por: registradoPor
    }).subscribe({
      next: (respuesta) => {
        // Subir adjuntos (si los hay) una vez creada la respuesta.
        const subidas = envio.archivos.map((a) =>
          this.respuestaService.subirAdjunto(respuesta.id, a.file)
        );
        if (subidas.length === 0) {
          this.respuestaGuardada = respuesta;
          this.guardandoRespuesta = false;
          return;
        }
        forkJoin(subidas).subscribe({
          next: (adjuntos) => {
            this.respuestaGuardada = { ...respuesta, adjuntos };
            this.guardandoRespuesta = false;
          },
          error: () => {
            // La respuesta se guardó; falló algún adjunto.
            this.respuestaGuardada = respuesta;
            this.errorGuardado = 'La actividad se guardó, pero algún archivo no pudo subirse';
            this.guardandoRespuesta = false;
          }
        });
      },
      error: () => {
        this.errorGuardado = 'No se pudo guardar la respuesta de la actividad';
        this.guardandoRespuesta = false;
      }
    });
  }

  /** Contexto de la actividad actual para la asistencia de IA */
  contextoActividad(): { nombre?: string; descripcion?: string; departamento?: string; tipo_flujo?: string } {
    const n = this.nodoEnEjecucion;
    if (!n) {
      return {};
    }
    return {
      nombre: n.nombre,
      descripcion: n.descripcion,
      departamento: n.departamento,
      tipo_flujo: n.tipo_flujo
    };
  }

  /** Reglas del flujo: condiciones de las transiciones que salen de la actividad actual */
  reglasActividad(): string[] {
    const n = this.nodoEnEjecucion;
    if (!n) {
      return [];
    }
    return this.conexiones
      .filter((c) => c.nodo_origen === n.id && c.condicion)
      .map((c) => {
        const destino = this.nodoPorId(c.nodo_destino);
        return `Si "${c.condicion}" → ${destino?.nombre || 'siguiente actividad'}`;
      });
  }

  cerrarEjecucion(): void {
    this.nodoEnEjecucion = null;
    this.formularioActivo = null;
    this.datosCapturados = null;
    this.respuestaGuardada = null;
    this.errorGuardado = null;
    this.guardandoRespuesta = false;
  }

  editar(): void {
    this.router.navigate(['/politicas', this.politicaId, 'editar']);
  }

  volver(): void {
    this.router.navigate(['/politicas']);
  }

  trackByNodo(_: number, n: Nodo): string { return n.id; }
  trackByConexion(_: number, c: Conexion): string { return c.id; }
}
