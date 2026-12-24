// faces : visages et ouverture de bouche (Vision d'Apple), pour cadrer sur celui qui parle.
// Usage : faces img1.jpg img2.jpg ...
// Sortie : une ligne JSON par image : [[cx, cy, largeur, hauteur, bouche], ...]
//   positions en fractions de l'image (origine en haut à gauche) ; bouche = hauteur des lèvres
//   intérieures / hauteur du visage (≈ 0 fermée, 0.1+ ouverte), -1 si introuvable.
import AppKit
import Foundation
import Vision

func r(_ x: Double) -> Double { (x * 1000).rounded() / 1000 }

for path in CommandLine.arguments.dropFirst() {
    var out: [[Double]] = []
    if let img = NSImage(contentsOfFile: path),
       let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) {
        let req = VNDetectFaceLandmarksRequest()
        try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
        for f in req.results ?? [] {
            let b = f.boundingBox
            var bouche = -1.0
            if let lips = f.landmarks?.innerLips, lips.pointCount > 0 {
                let ys = lips.normalizedPoints.map { Double($0.y) }
                bouche = (ys.max()! - ys.min()!)
            }
            out.append([r(Double(b.midX)), r(Double(1 - b.midY)), r(Double(b.width)), r(Double(b.height)), r(bouche)])
        }
    }
    let data = try! JSONSerialization.data(withJSONObject: out)
    print(String(data: data, encoding: .utf8)!)
}
