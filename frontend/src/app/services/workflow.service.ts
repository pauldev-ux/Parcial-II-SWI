import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { WorkflowInstancia } from '../models';
import { environment } from '../../environments/environment';

/**
 * Servicio que habla con el motor de workflow del backend.
 * Inicia instancias de ejecución, las consulta y avanza el flujo
 * completando actividades (el WorkflowEngine resuelve el siguiente paso).
 */
@Injectable({
  providedIn: 'root'
})
export class WorkflowService {
  private apiUrl = `${environment.apiUrl}/workflow`;

  constructor(private http: HttpClient) {}

  iniciar(politicaId: string, tramiteId?: string | null): Observable<WorkflowInstancia> {
    return this.http.post<WorkflowInstancia>(`${this.apiUrl}/iniciar`, {
      politica_id: politicaId,
      tramite_id: tramiteId ?? null
    });
  }

  obtener(instanciaId: string): Observable<WorkflowInstancia> {
    return this.http.get<WorkflowInstancia>(`${this.apiUrl}/${instanciaId}`);
  }

  listar(tramiteId?: string, politicaId?: string): Observable<WorkflowInstancia[]> {
    let params = new HttpParams();
    if (tramiteId) { params = params.set('tramite_id', tramiteId); }
    if (politicaId) { params = params.set('politica_id', politicaId); }
    return this.http.get<WorkflowInstancia[]>(this.apiUrl, { params });
  }

  completar(instanciaId: string, nodoId: string, datos: { [key: string]: any } = {}): Observable<WorkflowInstancia> {
    return this.http.post<WorkflowInstancia>(`${this.apiUrl}/${instanciaId}/completar`, {
      nodo_id: nodoId,
      datos
    });
  }
}
