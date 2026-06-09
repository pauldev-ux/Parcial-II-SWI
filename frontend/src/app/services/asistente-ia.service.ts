import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { AsistenciaIA, ComponenteFormulario } from '../models';

export interface ContextoAsistencia {
  actividad: {
    nombre?: string;
    descripcion?: string;
    departamento?: string;
    tipo_flujo?: string;
  };
  formulario: {
    nombre?: string;
    componentes: ComponenteFormulario[];
  };
  valores: { [key: string]: any };
  reglas: string[];
  politica_id?: string | null;
  nodo_id?: string | null;
}

@Injectable({
  providedIn: 'root'
})
export class AsistenteIaService {
  private apiUrl = 'http://localhost:8000/api/v1/ai';

  constructor(private http: HttpClient) {}

  asistirActividad(contexto: ContextoAsistencia): Observable<AsistenciaIA> {
    return this.http.post<AsistenciaIA>(`${this.apiUrl}/asistir-actividad`, contexto);
  }
}
