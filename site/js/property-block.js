import {createCustomElement} from './helpers/create-custom-element.js';

const HTML = `<style>
  :host {
    margin-top: 0.3em;
    margin-bottom: 0.9em;
    line-height: 1.5;
    display: block;
  }
  ::slotted(h4) { margin: 0 0.35em 0 0; display: inline; font-weight: bold; font-style: italic; font-size: inherit; }
  ::slotted(p:first-of-type) { display: inline; text-indent: 0; }
  ::slotted(p) { text-indent: 1em; margin: 0; }
</style>
<slot></slot>`;

const contentNode = document.createRange().createContextualFragment(HTML);
createCustomElement('property-block', contentNode);
