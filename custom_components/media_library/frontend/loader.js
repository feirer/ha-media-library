// Home Assistant replaces the element registry while it starts; elements defined before that are lost.
customElements.whenDefined('home-assistant').then(() => import('./card.js'));
