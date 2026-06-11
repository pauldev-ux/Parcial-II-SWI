import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  AuditoriaDocumental,
  ContextoDocumental,
  DocumentoMetadata
} from '../models';
import { environment } from '../../environments/environment';

/** Contexto de nodo para auditoría/permiso en cada operación documental. */
export interface ContextoNodo {
  politicaId?: string | null;
  nodoId?: string | null;
  observacion?: string | null;
}

/**
 * Servicio de gestión documental por trámite. Habla con los endpoints
 * /tramites/{id}/documentos. El almacenamiento físico (GridFS hoy, S3 mañana)
 * es transparente para el frontend.
 */
@Injectable({
  providedIn: 'root'
})
export class DocumentoService {
  private base = `${environment.apiUrl}/tramites`;

  constructor(private http: HttpClient) {}

  private params(ctx?: ContextoNodo): HttpParams {
    let p = new HttpParams();
    if (ctx?.politicaId) { p = p.set('politica_id', ctx.politicaId); }
    if (ctx?.nodoId) { p = p.set('nodo_id', ctx.nodoId); }
    if (ctx?.observacion) { p = p.set('observacion', ctx.observacion); }
    return p;
  }

  obtenerContexto(tramiteId: string): Observable<ContextoDocumental> {
    return this.http.get<ContextoDocumental>(`${this.base}/${tramiteId}/documentos/contexto`);
  }

  listar(tramiteId: string, ctx?: ContextoNodo): Observable<DocumentoMetadata[]> {
    return this.http.get<DocumentoMetadata[]>(`${this.base}/${tramiteId}/documentos`, {
      params: this.params(ctx)
    });
  }

  subir(tramiteId: string, archivo: File, ctx?: ContextoNodo): Observable<DocumentoMetadata> {
    const form = new FormData();
    form.append('archivo', archivo, archivo.name);
    return this.http.post<DocumentoMetadata>(`${this.base}/${tramiteId}/documentos`, form, {
      params: this.params(ctx)
    });
  }

  modificar(tramiteId: string, documentoId: string, archivo: File, ctx?: ContextoNodo): Observable<DocumentoMetadata> {
    const form = new FormData();
    form.append('archivo', archivo, archivo.name);
    return this.http.put<DocumentoMetadata>(
      `${this.base}/${tramiteId}/documentos/${documentoId}`,
      form,
      { params: this.params(ctx) }
    );
  }

  eliminar(tramiteId: string, documentoId: string, ctx?: ContextoNodo): Observable<void> {
    return this.http.delete<void>(`${this.base}/${tramiteId}/documentos/${documentoId}`, {
      params: this.params(ctx)
    });
  }

  auditoria(tramiteId: string): Observable<AuditoriaDocumental[]> {
    return this.http.get<AuditoriaDocumental[]>(`${this.base}/${tramiteId}/documentos/auditoria`);
  }

  /** URL de descarga (se abre en pestaña nueva; el token va por interceptor sólo en XHR,
   *  por eso para abrir directo usamos descarga vía blob en el componente). */
  urlDescarga(tramiteId: string, documentoId: string, ctx?: ContextoNodo): string {
    const qs = this.params(ctx).toString();
    return `${this.base}/${tramiteId}/documentos/${documentoId}/descargar${qs ? '?' + qs : ''}`;
  }

  descargarBlob(tramiteId: string, documentoId: string, ctx?: ContextoNodo): Observable<Blob> {
    return this.http.get(`${this.base}/${tramiteId}/documentos/${documentoId}/descargar`, {
      params: this.params(ctx),
      responseType: 'blob'
    });
  }
}
