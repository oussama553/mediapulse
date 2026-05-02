import 'dart:async';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:record/record.dart';
import 'package:path_provider/path_provider.dart';
import '../models/user.dart';
import '../services/api_service.dart';
import '../services/fingerprint_service.dart';

class RecordingScreen extends StatefulWidget {
  final User user;

  const RecordingScreen({super.key, required this.user});

  @override
  State<RecordingScreen> createState() => _RecordingScreenState();
}

class _RecordingScreenState extends State<RecordingScreen> {
  final AudioRecorder _audioRecorder = AudioRecorder();
  final ApiService _apiService = ApiService();
  final FingerprintService _fingerprintService = FingerprintService();
  
  bool _isRecording = false;
  Timer? _chunkTimer;
  int _chunkDurationSeconds = 10;
  String? _lastResult;

  @override
  void dispose() {
    _chunkTimer?.cancel();
    _audioRecorder.dispose();
    super.dispose();
  }

  Future<void> _startRecording() async {
    try {
      if (await _audioRecorder.hasPermission()) {
        setState(() {
          _isRecording = true;
          _lastResult = "Enregistrement en cours...";
        });
        
        await _recordChunk();
        
        // Start timer to record chunks repeatedly
        _chunkTimer = Timer.periodic(Duration(seconds: _chunkDurationSeconds), (timer) async {
          await _recordChunk();
        });
      } else {
        setState(() {
          _lastResult = "Permission microphone refusée";
        });
      }
    } catch (e) {
      print('Error starting recording: $e');
      setState(() {
        _isRecording = false;
        _lastResult = "Erreur: $e";
      });
    }
  }

  Future<void> _recordChunk() async {
    // If already recording from a previous chunk, stop it to get the file
    if (await _audioRecorder.isRecording()) {
      final path = await _audioRecorder.stop();
      if (path != null) {
        _processChunk(path);
      }
    }

    // Start new chunk
    final directory = await getTemporaryDirectory();
    final String filePath = '${directory.path}/chunk_${DateTime.now().millisecondsSinceEpoch}.wav';
    
    await _audioRecorder.start(
      const RecordConfig(encoder: AudioEncoder.wav, sampleRate: 16000, numChannels: 1),
      path: filePath,
    );
  }

  Future<void> _processChunk(String filePath) async {
    print('Processing chunk: $filePath');
    
    // 1. Calculate hashes on the frontend
    final hashes = await _fingerprintService.extractHashes(filePath);
    
    // 2. Send hashes to backend instead of raw audio
    print('Sending ${hashes.length} hashes to backend...');
    final result = await _apiService.detectHashes(hashes, widget.user.id ?? 0);
    
    if (result != null && mounted) {
      setState(() {
        if (result['detected'] == true) {
          _lastResult = "Match trouvé: ${result['channel']}\nPoints gagnés: ${result['points_earned']}";
        } else {
          _lastResult = "Aucun match trouvé pour ce segment.";
        }
      });
    }
    
    // Clean up file after sending
    try {
      final file = File(filePath);
      if (await file.exists()) {
        await file.delete();
      }
    } catch (e) {
      print('Error deleting temp file: $e');
    }
  }

  Future<void> _stopRecording() async {
    _chunkTimer?.cancel();
    if (await _audioRecorder.isRecording()) {
      final path = await _audioRecorder.stop();
      if (path != null) {
        _processChunk(path);
      }
    }
    setState(() {
      _isRecording = false;
      _lastResult = "Enregistrement arrêté.";
    });
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(24.0),
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          const Text(
            'Reconnaissance Audio',
            style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold, color: Color(0xFF111827)),
          ),
          const SizedBox(height: 16),
          const Text(
            "Appuyez pour commencer à écouter l'environnement et gagner des points.",
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: 16, color: Color(0xFF6B7280)),
          ),
          const SizedBox(height: 48),
          
          // Microphone Button
          GestureDetector(
            onTap: _isRecording ? _stopRecording : _startRecording,
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 300),
              width: 150,
              height: 150,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: _isRecording ? Colors.redAccent : const Color(0xFF6B4EFF),
                boxShadow: [
                  BoxShadow(
                    color: (_isRecording ? Colors.redAccent : const Color(0xFF6B4EFF)).withOpacity(0.4),
                    blurRadius: _isRecording ? 30 : 15,
                    spreadRadius: _isRecording ? 10 : 2,
                  ),
                ],
              ),
              child: Icon(
                _isRecording ? Icons.stop : Icons.mic,
                color: Colors.white,
                size: 64,
              ),
            ),
          ),
          
          const SizedBox(height: 48),
          
          // Result Box
          Container(
            width: double.infinity,
            padding: const EdgeInsets.all(24),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: const Color(0xFFE5E7EB)),
              boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.02), blurRadius: 10, offset: const Offset(0, 4))],
            ),
            child: Column(
              children: [
                const Text('Statut de la détection', style: TextStyle(fontWeight: FontWeight.bold, color: Color(0xFF111827))),
                const SizedBox(height: 12),
                Text(
                  _lastResult ?? "Prêt à enregistrer",
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    color: _lastResult != null && _lastResult!.contains("Match") ? const Color(0xFF4ade80) : const Color(0xFF6B7280),
                    fontSize: 16,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
