// sujet : où est la personne dans l'image (Vision d'Apple), pour recadrer un plan 16:9 en 9:16 sans la perdre.
// Usage : sujet img1.jpg img2.jpg ...
// Sortie : une ligne JSON par image : {"visages": [[cx, cy, l, h], ...], "corps": [[cx, cy, l, h], ...]}
//   fractions de l'image, origine en haut à gauche, triés du plus grand au plus petit.
import AppKit
import Foundation
import Vision

func r(_ x: Double) -> Double { (x * 1000).rounded() / 1000 }
func box(_ b: CGRect) -> [Double] { [r(Double(b.midX)), r(Double(1 - b.midY)), r(Double(b.width)), r(Double(b.height))] }

for path in CommandLine.arguments.dropFirst() {
    var faces: [[Double]] = [], bodies: [[Double]] = []
    if let img = NSImage(contentsOfFile: path),
       let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) {
        let f = VNDetectFaceRectanglesRequest()
        let h = VNDetectHumanRectanglesRequest()
        h.upperBodyOnly = false
        try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([f, h])
        faces = (f.results ?? []).map { box($0.boundingBox) }
        bodies = (h.results ?? []).map { box($0.boundingBox) }
    }
    faces.sort { $0[2] * $0[3] > $1[2] * $1[3] }
    bodies.sort { $0[2] * $0[3] > $1[2] * $1[3] }
    let data = try! JSONSerialization.data(withJSONObject: ["visages": faces, "corps": bodies])
    print(String(data: data, encoding: .utf8)!)
}
