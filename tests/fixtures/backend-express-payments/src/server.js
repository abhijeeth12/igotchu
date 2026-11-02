const express = require('express');
const orders = require('./routes/orders');
const webhooks = require('./routes/webhooks');
const admin = require('./routes/admin');

const app = express();
app.use(express.json());
app.use('/orders', orders);
app.use('/webhooks', webhooks);
app.use('/admin', admin);

app.listen(process.env.PORT || 3000);
