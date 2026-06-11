import { Component, OnInit } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { FormularioService } from '../../services/formulario.service';
import { UsuarioService } from '../../services/usuario.service';
import { ComponenteFormulario, Formulario, TipoComponente } from '../../models';

interface ItemPaleta {
  tipo: TipoComponente;
  icono: string;
  nombre: string;
}

@Component({
  selector: 'app-formulario-designer',
  templateUrl: './formulario-designer.component.html',
  styleUrls: ['./formulario-designer.component.css']
})
export class FormularioDesignerComponent implements OnInit {
  formularioId: string | null = null;

  nombre = '';
  descripcion = '';
  componentes: ComponenteFormulario[] = [];

  seleccionado: ComponenteFormulario | null = null;

  cargando = false;
  guardando = false;
  error: string | null = null;
  exito: string | null = null;

  private contador = 0;

  paleta: ItemPaleta[] = [
    { tipo: 'label', icono: '🏷️', nombre: 'Label' },
    { tipo: 'textarea', icono: '📝', nombre: 'Textarea' },
    { tipo: 'button', icono: '🔘', nombre: 'Button' },
    { tipo: 'grid', icono: '▦', nombre: 'Grid / Tabla' },
    { tipo: 'archivo', icono: '📎', nombre: 'Archivo / Imagen' }
  ];

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private formularioService: FormularioService,
    private usuarioService: UsuarioService
  ) {}

  ngOnInit(): void {
    this.formularioId = this.route.snapshot.paramMap.get('id');
    if (this.formularioId) {
      this.cargarFormulario(this.formularioId);
    }
  }

  cargarFormulario(id: string): void {
    this.cargando = true;
    this.formularioService.obtenerFormulario(id).subscribe({
      next: (f) => {
        this.nombre = f.nombre;
        this.descripcion = f.descripcion || '';
        this.componentes = (f.componentes || []).sort((a, b) => (a.orden || 0) - (b.orden || 0));
        this.contador = this.componentes.length;
        this.cargando = false;
      },
      error: () => {
        this.error = 'No se pudo cargar el formulario';
        this.cargando = false;
      }
    });
  }

  agregarComponente(tipo: TipoComponente): void {
    this.contador++;
    const nuevo: ComponenteFormulario = {
      id: 'cmp_' + Date.now() + '_' + this.contador,
      tipo,
      etiqueta: this.etiquetaPorDefecto(tipo),
      nombre_campo: tipo === 'textarea' || tipo === 'grid' || tipo === 'archivo' ? 'campo_' + this.contador : '',
      placeholder: '',
      requerido: false,
      orden: this.componentes.length,
      propiedades: tipo === 'grid' ? { columnas: ['Columna 1', 'Columna 2'] } : {}
    };
    this.componentes.push(nuevo);
    this.seleccionar(nuevo);
  }

  etiquetaPorDefecto(tipo: TipoComponente): string {
    switch (tipo) {
      case 'label': return 'Texto descriptivo';
      case 'textarea': return 'Nuevo campo';
      case 'button': return 'Botón';
      case 'grid': return 'Tabla';
      case 'archivo': return 'Adjuntar archivo';
    }
  }

  seleccionar(componente: ComponenteFormulario): void {
    this.seleccionado = componente;
  }

  eliminarComponente(componente: ComponenteFormulario): void {
    this.componentes = this.componentes.filter((c) => c.id !== componente.id);
    if (this.seleccionado?.id === componente.id) {
      this.seleccionado = null;
    }
    this.reordenar();
  }

  moverArriba(index: number): void {
    if (index <= 0) { return; }
    [this.componentes[index - 1], this.componentes[index]] =
      [this.componentes[index], this.componentes[index - 1]];
    this.reordenar();
  }

  moverAbajo(index: number): void {
    if (index >= this.componentes.length - 1) { return; }
    [this.componentes[index], this.componentes[index + 1]] =
      [this.componentes[index + 1], this.componentes[index]];
    this.reordenar();
  }

  reordenar(): void {
    this.componentes.forEach((c, i) => (c.orden = i));
  }

  // ===== Edición de columnas de un grid =====
  columnasTexto(componente: ComponenteFormulario): string {
    const cols = componente.propiedades?.['columnas'] || [];
    return cols.join(', ');
  }

  actualizarColumnas(componente: ComponenteFormulario, valor: string): void {
    if (!componente.propiedades) {
      componente.propiedades = {};
    }
    componente.propiedades['columnas'] = valor
      .split(',')
      .map((c) => c.trim())
      .filter((c) => c.length > 0);
  }

  guardar(): void {
    this.error = null;
    this.exito = null;

    if (!this.nombre.trim()) {
      this.error = 'El formulario debe tener un nombre';
      return;
    }

    this.reordenar();

    const datos: Formulario = {
      nombre: this.nombre.trim(),
      descripcion: this.descripcion.trim(),
      componentes: this.componentes
    };

    this.guardando = true;
    const usuario = this.usuarioService.obtenerUsuarioActualValue();
    const creadoPor = usuario?.nombre || usuario?.username || 'desconocido';

    if (this.formularioId) {
      this.formularioService.actualizarFormulario(this.formularioId, datos).subscribe({
        next: () => {
          this.exito = 'Formulario actualizado correctamente';
          this.guardando = false;
        },
        error: () => {
          this.error = 'Error al actualizar el formulario';
          this.guardando = false;
        }
      });
    } else {
      this.formularioService.crearFormulario(datos, creadoPor).subscribe({
        next: (creado) => {
          this.exito = 'Formulario creado correctamente';
          this.guardando = false;
          if (creado.id) {
            this.formularioId = creado.id;
            this.router.navigate(['/formularios', creado.id, 'editar']);
          }
        },
        error: () => {
          this.error = 'Error al crear el formulario';
          this.guardando = false;
        }
      });
    }
  }

  volver(): void {
    this.router.navigate(['/formularios']);
  }

  trackByComponente(_: number, c: ComponenteFormulario): string {
    return c.id;
  }
}
