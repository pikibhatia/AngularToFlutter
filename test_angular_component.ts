import { Component } from '@angular/core';

@Component({
  selector: 'app-hello',
  template: `
    <div class="hello-container">
      <h1>{{ title }}</h1>
      <p>{{ message }}</p>
      <button (click)="onClick()">Click me!</button>
    </div>
  `,
  styleUrls: ['./hello.component.css']
})
export class HelloComponent {
  title = 'Hello Angular';
  message = 'This is a test component';

  onClick() {
    this.message = 'Button clicked!';
  }
}