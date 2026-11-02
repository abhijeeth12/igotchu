import express from 'express';
import axios from 'axios';
import got from 'got';
import { authenticate } from './auth_middleware';

const app = express();
app.use(authenticate);
app.get('/reports', async (_req, res) => {
  const a = await axios.get('https://internal.example.com/a', { timeout: 2000 });
  const b = await got('https://internal.example.com/b').json();
  res.json({ a: a.data, b });
});
app.get('/healthz', (_req, res) => res.send('ok'));
app.listen(8080);
