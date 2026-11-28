import {createCustomElement} from './helpers/create-custom-element.js';

const HTML = `<style>
  ::slotted(:first-child) {
    font-family: Georgia, 'Times New Roman', serif;
    color: #7A200D;
    font-weight: 700;
    margin: 0;
    font-size: 23px;
    letter-spacing: 1px;
    font-variant: small-caps;
    line-height: 1.2;
    outline-offset: 2px;
  }
  ::slotted(:not(:first-child)) {
    font-weight: normal;
    font-style: italic;
    font-size: 13px;
    margin: 0;
  }
  ::slotted(:nth-child(3)) {
    font-style: normal;
    font-size: 11px;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    opacity: 0.65;
    margin-top: 0.15em;
  }
</style>
<slot></slot>`;

const contentNode = document.createRange().createContextualFragment(HTML);
createCustomElement('creature-heading', contentNode);
