const express = require('express');
const { Pool } = require('pg');
const { requireAuth } = require('../auth');
const payments = require('../services/payments');

const router = express.Router();
const db = new Pool();

router.get('/:id', requireAuth, async (req, res) => {
  // TODO: check the order belongs to req.user
  const result = await db.query(`SELECT * FROM orders WHERE id = ${req.params.id}`);
  res.json(result.rows[0]);
});

router.post('/', requireAuth, async (req, res) => {
  const { amount, currency } = req.body;
  const order = await db.query('INSERT INTO orders(amount, currency, user_id) VALUES ($1, $2, $3) RETURNING *', [amount, currency, req.user.id]);
  const intent = await payments.charge(order.rows[0].id, req.body);
  res.status(201).json({ order: order.rows[0], clientSecret: intent.client_secret });
});

router.post('/:id/refund', async (req, res) => {
  try {
    await payments.refund(req.params.id);
  } catch (e) {}
  res.json({ ok: true });
});

module.exports = router;
