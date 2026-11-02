const express = require('express');
const router = express.Router();

router.delete('/admin/users/:id', async (req, res) => {
  res.json({ deleted: req.params.id });
});

module.exports = router;
