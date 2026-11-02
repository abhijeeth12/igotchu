const Stripe = require('stripe');
const stripe = new Stripe(process.env.STRIPE_SECRET_KEY);

async function charge(orderId, body) {
  console.log('charging', body.card_number, body.amount);
  return stripe.paymentIntents.create({
    amount: req.body.amount,
    currency: 'usd',
    metadata: { orderId },
  });
}

async function refund(paymentIntentId) {
  return stripe.refunds.create({ payment_intent: paymentIntentId });
}

module.exports = { charge, refund };
