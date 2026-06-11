import { Component, Input, OnChanges, SimpleChanges } from '@angular/core';
import { ContextoDocumental, DocumentoMetadata, PermisoDocumental } from '../../models';
import { ContextoNodo, DocumentoService } from '../../services/documento.service';

/**
 * Panel de gestión documental de un trámite.
 *
 * El permiso vigente se deriva del nodo actual del workflow del trámite
 * (endpoint /documentos/contexto). Según ese permiso se habilita ver,
 * subir, modificar o eliminar. Cada operación registra auditoría con el nodo.
 */
@Component({
  selector: 'app-documentos-panel',
  templateUrl: './documentos-panel.component.html',
  styleUrls: ['./documentos-panel.component.css']
})
export class DocumentosPanelComponent implements OnChanges {
  @Input() tramiteId!: string;

  // Permiso/nodo impuestos por el contenedor (p.ej. la ejecución del workflow
  // dirige el panel según el nodo activo seleccionado). Si no se pasan, el
  // panel resuelve el contexto por sí mismo desde el backend.
  @Input() permisoForzado?: PermisoDocumental | null;
  @Input() politicaId?: string | null;
  @Input() nodoId?: string | null;
  @Input() nodoNombre?: string | null;

  contexto: ContextoDocumental | null = null;
  documentos: DocumentoMetadata[] = [];

  cargando = false;
  subiendo = false;
  error: string | null = null;
  mensaje: string | null = null;

  constructor(private documentoService: DocumentoService) {}

  ngOnChanges(changes: SimpleChanges): void {
    if (!this.tramiteId) {
      return;
    }
    // Reacciona a cambios de trámite o de nodo/permiso impuesto.
    if (changes['tramiteId'] || changes['permisoForzado'] || changes['nodoId'] || changes['politicaId']) {
      this.inicializar();
    }
  }

  private get ctx(): ContextoNodo {
    return {
      politicaId: this.contexto?.politica_id ?? null,
      nodoId: this.contexto?.nodo_id ?? null
    };
  }

  get permiso(): PermisoDocumental {
    return this.contexto?.permiso || 'ACCESO_COMPLETO';
  }

  puedeVer(): boolean { return this.permiso !== 'SIN_ACCESO'; }
  puedeSubir(): boolean { return this.permiso === 'ACCESO_COMPLETO'; }
  puedeModificar(): boolean { return this.permiso === 'VER_MODIFICAR' || this.permiso === 'ACCESO_COMPLETO'; }
  puedeEliminar(): boolean { return this.permiso === 'ACCESO_COMPLETO'; }

  inicializar(): void {
    this.error = null;
    this.mensaje = null;

    // Modo dirigido: el contenedor impone el permiso del nodo actual.
    if (this.permisoForzado) {
      this.contexto = {
        tramite_id: this.tramiteId,
        politica_id: this.politicaId ?? null,
        nodo_id: this.nodoId ?? null,
        nodo_nombre: this.nodoNombre ?? null,
        permiso: this.permisoForzado,
        tiene_workflow: true
      };
      if (this.puedeVer()) {
        this.listar();
      } else {
        this.documentos = [];
        this.cargando = false;
      }
      return;
    }

    this.cargando = true;
    this.documentoService.obtenerContexto(this.tramiteId).subscribe({
      next: (ctx) => {
        this.contexto = ctx;
        if (this.puedeVer()) {
          this.listar();
        } else {
          this.documentos = [];
          this.cargando = false;
        }
      },
      error: () => {
        // Sin contexto: asumimos acceso completo para no bloquear.
        this.contexto = {
          tramite_id: this.tramiteId,
          permiso: 'ACCESO_COMPLETO',
          tiene_workflow: false
        };
        this.listar();
      }
    });
  }

  listar(): void {
    this.cargando = true;
    this.documentoService.listar(this.tramiteId, this.ctx).subscribe({
      next: (docs) => {
        this.documentos = docs || [];
        this.cargando = false;
      },
      error: (err) => {
        this.error = err?.status === 403
          ? 'No tienes permiso para ver los documentos en este nodo'
          : 'Error al cargar documentos';
        this.cargando = false;
      }
    });
  }

  onSubir(event: Event): void {
    const input = event.target as HTMLInputElement;
    const archivo = input.files && input.files[0];
    if (!archivo) { return; }
    this.subiendo = true;
    this.error = null;
    this.mensaje = null;
    this.documentoService.subir(this.tramiteId, archivo, this.ctx).subscribe({
      next: () => {
        this.mensaje = `Documento "${archivo.name}" subido`;
        this.subiendo = false;
        input.value = '';
        this.listar();
      },
      error: (err) => {
        this.error = err?.error?.detail || 'Error al subir el documento';
        this.subiendo = false;
        input.value = '';
      }
    });
  }

  onModificar(doc: DocumentoMetadata, event: Event): void {
    const input = event.target as HTMLInputElement;
    const archivo = input.files && input.files[0];
    if (!archivo) { return; }
    this.error = null;
    this.mensaje = null;
    this.documentoService.modificar(this.tramiteId, doc.id, archivo, this.ctx).subscribe({
      next: () => {
        this.mensaje = `Documento "${doc.nombre_original}" actualizado a una nueva versión`;
        input.value = '';
        this.listar();
      },
      error: (err) => {
        this.error = err?.error?.detail || 'Error al modificar el documento';
        input.value = '';
      }
    });
  }

  descargar(doc: DocumentoMetadata): void {
    this.documentoService.descargarBlob(this.tramiteId, doc.id, this.ctx).subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = doc.nombre_original;
        a.click();
        URL.revokeObjectURL(url);
      },
      error: (err) => {
        this.error = err?.status === 403
          ? 'No tienes permiso para descargar en este nodo'
          : 'Error al descargar el documento';
      }
    });
  }

  eliminar(doc: DocumentoMetadata): void {
    if (!confirm(`¿Eliminar el documento "${doc.nombre_original}"?`)) { return; }
    this.error = null;
    this.mensaje = null;
    this.documentoService.eliminar(this.tramiteId, doc.id, this.ctx).subscribe({
      next: () => {
        this.mensaje = 'Documento eliminado';
        this.listar();
      },
      error: (err) => {
        this.error = err?.error?.detail || 'Error al eliminar el documento';
      }
    });
  }

  tamanoLegible(doc: DocumentoMetadata): string {
    const bytes = doc.tamaño || 0;
    if (bytes < 1024) { return bytes + ' B'; }
    if (bytes < 1024 * 1024) { return (bytes / 1024).toFixed(1) + ' KB'; }
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  }

  iconoPorTipo(mime?: string): string {
    if (!mime) { return '📄'; }
    if (mime.includes('pdf')) { return '📕'; }
    if (mime.includes('word') || mime.includes('document')) { return '📘'; }
    if (mime.startsWith('image/')) { return '🖼️'; }
    if (mime.includes('sheet') || mime.includes('excel')) { return '📗'; }
    return '📄';
  }

  trackByDoc(_: number, d: DocumentoMetadata): string { return d.id; }
}
