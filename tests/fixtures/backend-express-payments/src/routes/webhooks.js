const express = require('express');
const router = express.Router();

router.post('/stripe', async (req, res) => {
  const event = req.body;
  if (event.type === 'payment_intent.succeeded') {
    // mark order paid
  }
  res.json({ received: true });
});

module.exports = router;
