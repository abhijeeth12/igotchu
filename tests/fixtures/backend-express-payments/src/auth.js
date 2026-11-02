const jwt = require('jsonwebtoken');
const SECRET = process.env.JWT_SECRET || 'dev-secret-change-me-123';

function requireAuth(req, res, next) {
  try {
    req.user = jwt.verify(req.headers.authorization.split(' ')[1], SECRET);
    next();
  } catch (e) {
    res.status(401).json({ error: 'unauthorized' });
  }
}
module.exports = { requireAuth };
