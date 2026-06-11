import { Component, OnDestroy, OnInit } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { Subscription, of, timer } from 'rxjs';
import { catchError, switchMap } from 'rxjs/operators';

import { TramiteService } from '../../services/tramite.service';
import { WorkflowService } from '../../services/workflow.service';
import { PoliticaService } from '../../services/politica.service';
import { FormularioService } from '../../services/formulario.service';
import { RespuestaService } from '../../services/respuesta.service';
import { UsuarioService } from '../../services/usuario.service';
import { EnvioFormulario } from '../../components/form-renderer/form-renderer.component';
import {
  Conexion,
  Formulario,
  Nodo,
  PermisoDocumental,
  PoliticaNegocio,
  Tramite,
  WorkflowInstancia
} from '../../models';

const REFRESCO_MS = 4000;

@Component({
  selector: 'app-ejecucion',
  templateUrl: './ejecucion.component.html',
  styleUrls: ['./ejecucion.component.css']
})
export class EjecucionComponent implements OnInit, OnDestroy {
  tramiteId = '';
  tramite: Tramite | null = null;

  instancia: WorkflowInstancia | null = null;

  // Diagrama
  politica: PoliticaNegocio | null = null;
  nodos: Nodo[] = [];
  conexiones: Conexion[] = [];

  // Selección de política cuando aún no hay instancia
  politicas: PoliticaNegocio[] = [];
  politicaSeleccionada = '';

  // Actividad en ejecución
  nodoSeleccionado: Nodo | null = null;
  formularioActivo: Formulario | null = null;
  cargandoFormulario = false;
  datosRapidos = '';

  cargando = false;
  iniciando = false;
  error: string | null = null;
  mensaje: string | null = null;

  // Geometría de calles
  readonly MARGEN_IZQ = 160;
  readonly ANCHO_LIENZO = 1100;

  private sub?: Subscription;

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private tramiteService: TramiteService,
    private workflowService: WorkflowService,
    private politicaService: PoliticaService,
    private formularioService: FormularioService,
    private respuestaService: RespuestaService,
    private usuarioService: UsuarioService
  ) {}

  ngOnInit(): void {
    this.tramiteId = this.route.snapshot.paramMap.get('tramiteId') || '';
    this.cargarTramite();
    this.cargarInstancia();
  }

  ngOnDestroy(): void {
    this.sub?.unsubscribe();
  }

  // ===================== Carga inicial =====================
  cargarTramite(): void {
    this.tramiteService.obtenerPorId(this.tramiteId).subscribe({
      next: (t) => (this.tramite = t),
      error: () => (this.error = 'No se pudo cargar el trámite')
    });
  }

  cargarInstancia(): void {
    this.cargando = true;
    this.workflowService.listar(this.tramiteId).subscribe({
      next: (lista) => {
        if (lista && lista.length > 0) {
          this.aplicarInstancia(lista[0]);
          this.iniciarPolling();
        } else {
          this.cargarPoliticas();
        }
        this.cargando = false;
      },
      error: () => {
        this.error = 'No se pudo consultar la ejecución del trámite';
        this.cargando = false;
      }
    });
  }

  cargarPoliticas(): void {
    this.politicaService.listarPoliticas().subscribe({
      next: (data) => (this.politicas = (data || []).filter((p) => p.estado !== 'eliminada')),
      error: () => (this.politicas = [])
    });
  }

  iniciarWorkflow(): void {
    if (!this.politicaSeleccionada) {
      this.error = 'Selecciona una política para iniciar la ejecución';
      return;
    }
    this.iniciando = true;
    this.error = null;
    this.workflowService.iniciar(this.politicaSeleccionada, this.tramiteId).subscribe({
      next: (inst) => {
        this.aplicarInstancia(inst);
        this.iniciarPolling();
        this.iniciando = false;
        this.mensaje = 'Ejecución iniciada';
      },
      error: (err) => {
        this.error = err?.error?.detail || 'No se pudo iniciar la ejecución';
        this.iniciando = false;
      }
    });
  }

  private aplicarInstancia(inst: WorkflowInstancia): void {
    this.instancia = inst;
    if (!this.politica || this.politica.id !== inst.politica_id) {
      this.cargarPolitica(inst.politica_id);
    }
    // Mantener el nodo seleccionado si sigue activo; si no, tomar el primero.
    const sigueActivo = this.nodoSeleccionado && inst.activos.includes(this.nodoSeleccionado.id);
    if (!sigueActivo) {
      const primero = inst.activos_detalle[0];
      this.nodoSeleccionado = primero ? this.nodoPorId(primero.id) || null : null;
      this.formularioActivo = null;
      if (this.nodoSeleccionado) {
        this.cargarFormulario(this.nodoSeleccionado);
      }
    }
  }

  cargarPolitica(id: string): void {
    this.politicaService.obtenerPolitica(id).subscribe({
      next: (p) => {
        this.politica = p;
        this.nodos = (p.nodos || []).map((n: any, i: number) => this.normalizarNodo(n, i));
        this.conexiones = (p.conexiones || []) as Conexion[];
        // Reintenta seleccionar el nodo activo ahora que hay nodos.
        if (this.instancia && !this.nodoSeleccionado) {
          const primero = this.instancia.activos_detalle[0];
          if (primero) {
            this.nodoSeleccionado = this.nodoPorId(primero.id) || null;
            if (this.nodoSeleccionado) { this.cargarFormulario(this.nodoSeleccionado); }
          }
        }
      },
      error: () => (this.error = 'No se pudo cargar el diagrama de la política')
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
      permiso_documental: n.permiso_documental || 'ACCESO_COMPLETO',
      x: n.x !== undefined ? n.x : 120 + (i % 4) * 180,
      y: n.y !== undefined ? n.y : 100 + Math.floor(i / 4) * 140,
      orden: n.orden !== undefined ? n.orden : i
    };
  }

  // ===================== Polling =====================
  private iniciarPolling(): void {
    if (this.sub || !this.instancia) {
      return;
    }
    const instanciaId = this.instancia.id;
    this.sub = timer(REFRESCO_MS, REFRESCO_MS)
      .pipe(switchMap(() => this.workflowService.obtener(instanciaId).pipe(catchError(() => of(null)))))
      .subscribe((inst) => {
        if (inst) {
          this.aplicarInstancia(inst);
        }
      });
  }

  // ===================== Estado de nodos =====================
  nodoPorId(id: string): Nodo | undefined {
    return this.nodos.find((n) => n.id === id);
  }

  estadoNodo(id: string): 'activo' | 'completado' | 'finalizado' | 'pendiente' {
    if (!this.instancia) { return 'pendiente'; }
    if (this.instancia.finalizados.includes(id)) { return 'finalizado'; }
    if (this.instancia.activos.includes(id)) { return 'activo'; }
    if (this.instancia.completados.includes(id)) { return 'completado'; }
    return 'pendiente';
  }

  get completadosDetalle(): Nodo[] {
    if (!this.instancia) { return []; }
    return this.instancia.completados
      .map((id) => this.nodoPorId(id))
      .filter((n): n is Nodo => !!n && n.tipo_nodo === 'actividad');
  }

  get pendientesDetalle(): Nodo[] {
    if (!this.instancia) { return []; }
    return this.nodos.filter(
      (n) => n.tipo_nodo === 'actividad' && this.estadoNodo(n.id) === 'pendiente'
    );
  }

  // ===================== Selección / ejecución =====================
  seleccionarActiva(id: string): void {
    const nodo = this.nodoPorId(id);
    if (!nodo) { return; }
    this.nodoSeleccionado = nodo;
    this.datosRapidos = '';
    this.cargarFormulario(nodo);
  }

  cargarFormulario(nodo: Nodo): void {
    this.formularioActivo = null;
    if (!nodo.formulario_id) {
      return;
    }
    this.cargandoFormulario = true;
    this.formularioService.obtenerFormulario(nodo.formulario_id).subscribe({
      next: (f) => {
        this.formularioActivo = f;
        this.cargandoFormulario = false;
      },
      error: () => {
        this.cargandoFormulario = false;
      }
    });
  }

  onEnviarFormulario(envio: EnvioFormulario): void {
    if (!this.nodoSeleccionado) { return; }
    // Persistir la respuesta del formulario (best-effort) y avanzar el flujo.
    this.persistirRespuesta(this.nodoSeleccionado, envio);
    this.avanzar(this.nodoSeleccionado, envio.datos);
  }

  completarSinFormulario(): void {
    if (!this.nodoSeleccionado) { return; }
    this.avanzar(this.nodoSeleccionado, this.parseDatosRapidos(this.datosRapidos));
  }

  private avanzar(nodo: Nodo, datos: { [key: string]: any }): void {
    if (!this.instancia) { return; }
    this.error = null;
    this.mensaje = null;
    this.workflowService.completar(this.instancia.id, nodo.id, datos).subscribe({
      next: (inst) => {
        this.mensaje = `Actividad "${nodo.nombre}" completada`;
        this.nodoSeleccionado = null;
        this.formularioActivo = null;
        this.datosRapidos = '';
        this.aplicarInstancia(inst);
      },
      error: (err) => {
        this.error = err?.error?.detail || 'No se pudo completar la actividad';
      }
    });
  }

  private persistirRespuesta(nodo: Nodo, envio: EnvioFormulario): void {
    const usuario = this.usuarioService.obtenerUsuarioActualValue();
    this.respuestaService.crear({
      politica_id: this.instancia?.politica_id || '',
      nodo_id: nodo.id,
      formulario_id: this.formularioActivo?.id || null,
      formulario_nombre: this.formularioActivo?.nombre || null,
      datos: envio.datos,
      registrado_por: usuario?.nombre || usuario?.username || null
    }).subscribe({
      next: (resp) => {
        envio.archivos.forEach((a) => {
          this.respuestaService.subirAdjunto(resp.id, a.file).subscribe({ error: () => {} });
        });
      },
      error: () => {} // la persistencia de la respuesta no debe bloquear el flujo
    });
  }

  private parseDatosRapidos(texto: string): { [key: string]: any } {
    const datos: { [key: string]: any } = {};
    (texto || '').split(',').forEach((par) => {
      const idx = par.indexOf('=');
      if (idx > 0) {
        const clave = par.slice(0, idx).trim();
        const bruto = par.slice(idx + 1).trim();
        const num = Number(bruto);
        datos[clave] = bruto !== '' && !isNaN(num) ? num : bruto;
      }
    });
    return datos;
  }

  // ===================== Documentos (permiso del nodo actual) =====================
  get permisoNodoActual(): PermisoDocumental {
    return (this.nodoSeleccionado?.permiso_documental as PermisoDocumental) || 'ACCESO_COMPLETO';
  }

  // ===================== Geometría de calles (solo lectura) =====================
  get mostrarCarriles(): boolean {
    return this.nodos.some((n) => !!n.departamento);
  }

  get altoLienzo(): number {
    const maxY = this.nodos.reduce((m, n) => Math.max(m, n.y), 0);
    return Math.max(560, maxY + 90);
  }

  get carriles(): { nombre: string; y: number; alto: number; centroY: number }[] {
    const grupos: { [dep: string]: number[] } = {};
    this.nodos.forEach((n) => {
      const dep = n.departamento || 'Sin asignar';
      if (!grupos[dep]) { grupos[dep] = []; }
      grupos[dep].push(n.y);
    });
    return Object.keys(grupos).map((dep) => {
      const ys = grupos[dep];
      const y = Math.max(0, Math.min(...ys) - 55);
      const maxY = Math.max(...ys) + 55;
      return { nombre: dep, y, alto: maxY - y, centroY: (y + maxY) / 2 };
    });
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

  volver(): void {
    this.router.navigate(['/tramites']);
  }

  trackByNodo(_: number, n: Nodo): string { return n.id; }
  trackByConexion(_: number, c: Conexion): string { return c.id; }
  trackByCarril(_: number, c: { nombre: string }): string { return c.nombre; }
}
