import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { Formulario } from '../models';
import { environment } from '../../environments/environment';

@Injectable({
  providedIn: 'root'
})
export class FormularioService {
  private apiUrl = `${environment.apiUrl}/formularios`;

  constructor(private http: HttpClient) {}

  crearFormulario(formulario: Formulario, creadoPor: string): Observable<Formulario> {
    return this.http.post<Formulario>(this.apiUrl, formulario, {
      params: { creado_por: creadoPor }
    });
  }

  obtenerFormulario(id: string): Observable<Formulario> {
    return this.http.get<Formulario>(`${this.apiUrl}/${id}`);
  }

  listarFormularios(creadoPor?: string): Observable<Formulario[]> {
    let params = {};
    if (creadoPor) {
      params = { creado_por: creadoPor };
    }
    return this.http.get<Formulario[]>(this.apiUrl, { params });
  }

  actualizarFormulario(id: string, formulario: Partial<Formulario>): Observable<Formulario> {
    return this.http.put<Formulario>(`${this.apiUrl}/${id}`, formulario);
  }

  eliminarFormulario(id: string): Observable<any> {
    return this.http.delete(`${this.apiUrl}/${id}`);
  }
}
