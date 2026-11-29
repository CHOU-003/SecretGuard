const express = require('express');
const router = express.Router();
const { createScan, listScans, getScanById, listBranches, exportScans } = require('../controllers/scanController');
const authenticateAdmin = require('../middleware/authenticateAdmin');
const authenticateService = require('../middleware/authenticateService');

// Python secret-detector gọi vào, dùng API key riêng
router.post('/', authenticateService, createScan);

// Frontend gọi vào, dùng JWT admin
router.get('/', authenticateAdmin, listScans);
router.get('/branches', authenticateAdmin, listBranches);
router.get('/export', authenticateAdmin, exportScans);
router.get('/:id', authenticateAdmin, getScanById);

// Extension VS Code gọi vào (JWT admin), luôn đánh dấu nguồn là 'vscode'
router.post(
  '/vscode',
  authenticateAdmin,
  (req, _res, next) => { req.body.trigger_type = 'vscode'; next(); },
  createScan
);

module.exports = router;