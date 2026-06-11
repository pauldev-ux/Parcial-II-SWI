import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { AsistenciaIA, ComponenteFormulario } from '../models';
import { environment } from '../../environments/environment';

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
  private apiUrl = `${environment.apiUrl}/ai`;

  constructor(private http: HttpClient) {}

  asistirActividad(contexto: ContextoAsistencia): Observable<AsistenciaIA> {
    return this.http.post<AsistenciaIA>(`${this.apiUrl}/asistir-actividad`, contexto);
  }

  /** Mapea un texto dictado a los campos del formulario (voz → campos). */
  llenarPorVoz(payload: {
    texto: string;
    formulario: { nombre?: string; componentes: ComponenteFormulario[] };
    actividad?: ContextoAsistencia['actividad'];
  }): Observable<LlenadoVoz> {
    return this.http.post<LlenadoVoz>(`${this.apiUrl}/llenar-por-voz`, payload);
  }
}

export interface LlenadoVoz {
  valores: { [key: string]: any };
  no_mapeado: string[];
  fuente: 'ia' | 'local';
}
