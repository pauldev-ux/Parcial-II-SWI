import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { FormRendererComponent } from './form-renderer/form-renderer.component';

/**
 * Módulo compartido con componentes reutilizables entre páginas
 * (p.ej. el renderizador de formularios dinámicos).
 */
@NgModule({
  declarations: [FormRendererComponent],
  imports: [CommonModule, FormsModule],
  exports: [FormRendererComponent]
})
export class SharedModule {}
