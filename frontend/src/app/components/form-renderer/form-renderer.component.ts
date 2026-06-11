import { Component, EventEmitter, Input, NgZone, Output } from '@angular/core';
import { AsistenciaIA, ComponenteFormulario, SugerenciaIA } from '../../models';
import { AsistenteIaService, ContextoAsistencia } from '../../services/asistente-ia.service';

/** Archivo elegido por el funcionario, ligado al campo del componente. */
export interface ArchivoSeleccionado {
  campo: string;
  file: File;
}

/** Carga emitida al completar el formulario: datos + archivos pendientes de subir. */
export interface EnvioFormulario {
  datos: { [key: string]: any };
  archivos: ArchivoSeleccionado[];
}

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

  /** Emite los datos capturados + los archivos seleccionados al enviar */
  @Output() enviar = new EventEmitter<EnvioFormulario>();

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
  /** Archivos elegidos por cada componente de tipo archivo (clave = nombre del campo) */
  archivosGrid: { [campo: string]: File[] } = {};

  asistencia: AsistenciaIA | null = null;
  cargandoIA = false;
  private debounceIA: any = null;

  // ===== Llenado por voz =====
  escuchando = false;
  cargandoVoz = false;
  ultimoDictado = '';
  vozMensaje: string | null = null;
  vozError: string | null = null;
  /** Campos obligatorios vacíos detectados al intentar enviar */
  erroresEnvio: string[] = [];
  private recognition: any = null;

  constructor(private asistenteIa: AsistenteIaService, private zone: NgZone) {}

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

  // ===== Archivos adjuntos =====
  archivosDe(componente: ComponenteFormulario): File[] {
    const campo = this.campoNombre(componente);
    return this.archivosGrid[campo] || [];
  }

  onArchivosSeleccionados(componente: ComponenteFormulario, event: Event): void {
    if (this.soloLectura) {
      return;
    }
    const input = event.target as HTMLInputElement;
    const campo = this.campoNombre(componente);
    this.archivosGrid[campo] = input.files ? Array.from(input.files) : [];
  }

  /** Lista plana de archivos seleccionados, etiquetados por campo */
  private archivosSeleccionados(): ArchivoSeleccionado[] {
    const out: ArchivoSeleccionado[] = [];
    Object.keys(this.archivosGrid).forEach((campo) => {
      (this.archivosGrid[campo] || []).forEach((file) => out.push({ campo, file }));
    });
    return out;
  }

  /** Construye el objeto de datos actual (incluye grids y nombres de archivos) */
  construirValores(): { [key: string]: any } {
    const datos: { [key: string]: any } = { ...this.valores };
    this.componentesOrdenados
      .filter((c) => c.tipo === 'grid')
      .forEach((c) => {
        datos[this.campoNombre(c)] = this.filasDe(c);
      });
    this.componentesOrdenados
      .filter((c) => c.tipo === 'archivo')
      .forEach((c) => {
        datos[this.campoNombre(c)] = this.archivosDe(c).map((f) => f.name);
      });
    return datos;
  }

  /** ¿Un componente requerido está vacío? */
  private campoVacio(c: ComponenteFormulario): boolean {
    const campo = this.campoNombre(c);
    if (c.tipo === 'textarea') {
      const v = this.valores[campo];
      return v === undefined || v === null || (typeof v === 'string' && !v.trim());
    }
    if (c.tipo === 'archivo') {
      return this.archivosDe(c).length === 0;
    }
    if (c.tipo === 'grid') {
      return this.filasDe(c).length === 0;
    }
    return false;
  }

  onEnviar(): void {
    if (this.soloLectura) {
      return;
    }
    // Validación de campos obligatorios antes de enviar
    const faltantes = this.componentesOrdenados
      .filter((c) => c.requerido && this.campoVacio(c))
      .map((c) => c.etiqueta || this.campoNombre(c));
    if (faltantes.length > 0) {
      this.erroresEnvio = faltantes;
      return;
    }
    this.erroresEnvio = [];
    this.enviar.emit({
      datos: this.construirValores(),
      archivos: this.archivosSeleccionados()
    });
  }

  // ===== Llenado por voz (Web Speech API) =====
  get vozSoportada(): boolean {
    const w = window as any;
    return !!(w.webkitSpeechRecognition || w.SpeechRecognition);
  }

  dictar(): void {
    if (this.soloLectura || this.escuchando) {
      return;
    }
    const w = window as any;
    const SR = w.webkitSpeechRecognition || w.SpeechRecognition;
    if (!SR) {
      this.vozError = 'Tu navegador no soporta dictado por voz. Usa Chrome o Edge.';
      return;
    }
    this.vozError = null;
    this.vozMensaje = null;
    const rec = new SR();
    rec.lang = 'es-ES';
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    this.recognition = rec;

    rec.onresult = (e: any) => {
      const texto = e.results[0][0].transcript || '';
      this.zone.run(() => this.procesarDictado(texto));
    };
    rec.onerror = (e: any) => {
      this.zone.run(() => {
        this.escuchando = false;
        this.vozError = 'No se pudo reconocer la voz' + (e?.error ? ` (${e.error})` : '') + '.';
      });
    };
    rec.onend = () => {
      this.zone.run(() => (this.escuchando = false));
    };

    this.escuchando = true;
    rec.start();
  }

  detenerDictado(): void {
    if (this.recognition) {
      try { this.recognition.stop(); } catch { /* noop */ }
    }
    this.escuchando = false;
  }

  private procesarDictado(texto: string): void {
    this.ultimoDictado = texto;
    if (!texto.trim()) {
      this.vozError = 'No se captó audio. Intenta de nuevo.';
      return;
    }
    this.cargandoVoz = true;
    this.asistenteIa.llenarPorVoz({
      texto,
      formulario: { nombre: this.formularioNombre, componentes: this.componentes },
      actividad: this.actividad || {}
    }).subscribe({
      next: (res) => {
        const llenados: string[] = [];
        Object.keys(res.valores || {}).forEach((campo) => {
          this.valores[campo] = res.valores[campo];
          llenados.push(campo);
        });
        this.cargandoVoz = false;
        this.vozMensaje = llenados.length
          ? `Campos llenados (${res.fuente === 'ia' ? 'IA' : 'local'}): ${llenados.join(', ')}. Revisa y corrige antes de guardar.`
          : 'No se pudo asociar el dictado a ningún campo. Revisa el formulario.';
        // Dispara la validación/asistencia con los nuevos valores
        this.onCampoCambiado();
      },
      error: () => {
        this.cargandoVoz = false;
        this.vozError = 'Error al procesar el dictado en el servidor.';
      }
    });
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
