/**
 * Open Arena — Frontend App Entry
 *
 * The main SandBox component is in SandBox.jsx
 * (same component from the artifact, now connected to real API).
 *
 * To use with real API:
 * 1. Import the api client: import api from './api'
 * 2. Replace simulated responses with api calls
 * 3. Example: const result = await api.chatComplete({...})
 */

import SandBox from "./SandBox.jsx";

export default function App() {
  return <SandBox />;
}
