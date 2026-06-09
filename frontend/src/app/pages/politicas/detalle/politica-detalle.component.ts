import { Component, OnInit } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { PoliticaService } from '../../../services/politica.service';
import { FormularioService } from '../../../services/formulario.service';
import { Conexion, Formulario, Nodo, PoliticaNegocio } from '../../../models';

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

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private politicaService: PoliticaService,
    private formularioService: FormularioService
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

  onEnviarFormulario(datos: { [key: string]: any }): void {
    // En ejecución real se persistiría junto al trámite; aquí se confirma la captura.
    this.datosCapturados = datos;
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
