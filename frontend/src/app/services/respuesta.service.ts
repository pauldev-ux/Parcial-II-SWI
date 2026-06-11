import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { AdjuntoRespuesta, RespuestaFormulario } from '../models';
import { environment } from '../../environments/environment';

/** Payload para crear una respuesta de formulario. */
export interface RespuestaCreate {
  politica_id: string;
  nodo_id: string;
  formulario_id?: string | null;
  formulario_nombre?: string | null;
  datos: { [key: string]: any };
  registrado_por?: string | null;
}

/**
 * Servicio de respuestas de formulario: persiste los datos capturados por
 * el funcionario al completar una actividad y sube los archivos adjuntos.
 */
@Injectable({
  providedIn: 'root'
})
export class RespuestaService {
  private apiUrl = `${environment.apiUrl}/respuestas`;

  constructor(private http: HttpClient) {}

  crear(payload: RespuestaCreate): Observable<RespuestaFormulario> {
    return this.http.post<RespuestaFormulario>(this.apiUrl, payload);
  }

  subirAdjunto(respuestaId: string, archivo: File): Observable<AdjuntoRespuesta> {
    const form = new FormData();
    form.append('archivo', archivo, archivo.name);
    return this.http.post<AdjuntoRespuesta>(`${this.apiUrl}/${respuestaId}/adjuntos`, form);
  }

  listar(politicaId: string, nodoId?: string): Observable<RespuestaFormulario[]> {
    let params: { [k: string]: string } = { politica_id: politicaId };
    if (nodoId) {
      params['nodo_id'] = nodoId;
    }
    return this.http.get<RespuestaFormulario[]>(this.apiUrl, { params });
  }

  urlAdjunto(respuestaId: string, adjuntoId: string): string {
    return `${this.apiUrl}/${respuestaId}/adjuntos/${adjuntoId}/descargar`;
  }
}
