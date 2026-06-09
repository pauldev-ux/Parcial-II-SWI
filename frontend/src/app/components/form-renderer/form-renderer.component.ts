import { Component, EventEmitter, Input, Output } from '@angular/core';
import { AsistenciaIA, ComponenteFormulario, SugerenciaIA } from '../../models';
import { AsistenteIaService, ContextoAsistencia } from '../../services/asistente-ia.service';

/**
 * Renderiza un formulario dinámico a partir de su configuración de componentes.
 * Se usa tanto como vista previa en el diseñador como en la ejecución real
 * dentro de una actividad de la política de negocio.
 */
@Component({
  selector: 'app-form-renderer',
  templateUrl: './form-renderer.component.html',
  styleUrls: ['./form-renderer.component.css']
})
export class FormRendererComponent {
  @Input() componentes: ComponenteFormulario[] = [];
  /** Modo solo lectura (vista previa); deshabilita la captura de datos */
  @Input() soloLectura = false;
  /** Texto del botón de envío del formulario completo */
  @Input() textoEnviar = 'Enviar';
  /** Mostrar el botón de envío general */
  @Input() mostrarEnviar = true;

  /** Valores capturados por nombre_campo */
  @Output() enviar = new EventEmitter<{ [key: string]: any }>();

  // ===== Asistencia de IA durante el llenado =====
  /** Activa el panel de asistente IA contextual */
  @Input() asistenciaIA = false;
  /** Actividad actual del diagrama (contexto para la IA) */
  @Input() actividad: ContextoAsistencia['actividad'] = {};
  /** Reglas del flujo (condiciones de las transiciones salientes) */
  @Input() reglas: string[] = [];
  /** Nombre del formulario (contexto para la IA) */
  @Input() formularioNombre = '';
  @Input() politicaId: string | null = null;
  @Input() nodoId: string | null = null;

  valores: { [key: string]: any } = {};
  /** Filas por cada componente de tipo grid (clave = id del componente) */
  filasGrid: { [componenteId: string]: any[] } = {};

  asistencia: AsistenciaIA | null = null;
  cargandoIA = false;
  private debounceIA: any = null;

  constructor(private asistenteIa: AsistenteIaService) {}

  get componentesOrdenados(): ComponenteFormulario[] {
    return [...(this.componentes || [])].sort((a, b) => (a.orden || 0) - (b.orden || 0));
  }

  columnasGrid(componente: ComponenteFormulario): string[] {
    const cols = componente.propiedades?.['columnas'];
    if (Array.isArray(cols) && cols.length > 0) {
      return cols;
    }
    return ['Columna 1', 'Columna 2'];
  }

  filasDe(componente: ComponenteFormulario): any[] {
    if (!this.filasGrid[componente.id]) {
      this.filasGrid[componente.id] = [];
    }
    return this.filasGrid[componente.id];
  }

  agregarFila(componente: ComponenteFormulario): void {
    if (this.soloLectura) {
      return;
    }
    const fila: { [key: string]: any } = {};
    this.columnasGrid(componente).forEach((c) => (fila[c] = ''));
    this.filasDe(componente).push(fila);
  }

  eliminarFila(componente: ComponenteFormulario, index: number): void {
    if (this.soloLectura) {
      return;
    }
    this.filasDe(componente).splice(index, 1);
  }

  campoNombre(componente: ComponenteFormulario): string {
    return componente.nombre_campo || componente.id;
  }

  /** Construye el objeto de datos actual (incluye grids) */
  construirValores(): { [key: string]: any } {
    const datos: { [key: string]: any } = { ...this.valores };
    this.componentesOrdenados
      .filter((c) => c.tipo === 'grid')
      .forEach((c) => {
        datos[this.campoNombre(c)] = this.filasDe(c);
      });
    return datos;
  }

  onEnviar(): void {
    if (this.soloLectura) {
      return;
    }
    this.enviar.emit(this.construirValores());
  }

  // ===== Asistencia de IA durante el llenado =====

  /** Se invoca al cambiar un campo: dispara la asistencia con un pequeño retardo */
  onCampoCambiado(): void {
    if (!this.asistenciaIA || this.soloLectura) {
      return;
    }
    if (this.debounceIA) {
      clearTimeout(this.debounceIA);
    }
    this.debounceIA = setTimeout(() => this.solicitarAsistencia(), 900);
  }

  solicitarAsistencia(): void {
    if (!this.asistenciaIA) {
      return;
    }
    this.cargandoIA = true;
    const contexto: ContextoAsistencia = {
      actividad: this.actividad || {},
      formulario: {
        nombre: this.formularioNombre,
        componentes: this.componentes
      },
      valores: this.construirValores(),
      reglas: this.reglas || [],
      politica_id: this.politicaId,
      nodo_id: this.nodoId
    };

    this.asistenteIa.asistirActividad(contexto).subscribe({
      next: (res) => {
        this.asistencia = res;
        this.cargandoIA = false;
      },
      error: () => {
        this.cargandoIA = false;
      }
    });
  }

  aplicarSugerencia(sug: SugerenciaIA): void {
    if (!sug.campo || sug.valor_sugerido === undefined) {
      return;
    }
    this.valores[sug.campo] = sug.valor_sugerido;
  }

  claseValidacion(nivel: string): string {
    if (nivel === 'error') { return 'ia-val-error'; }
    if (nivel === 'advertencia') { return 'ia-val-warn'; }
    return 'ia-val-ok';
  }

  trackByComponente(_: number, c: ComponenteFormulario): string {
    return c.id;
  }
}
